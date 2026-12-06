# Serializability and Cache Value Contracts

A MyBatis query can map SQL into Java objects cleanly yet still fail when the result is placed into the second-level cache. The cause usually lies in a non-serializable child property or a mistaken assumption that the cache always returns the exact original Java object.

When designing cached values, establish two things: whether all stored data can pass through the cache's storage mechanism, and whether values retrieved from cache preserve the exact semantics of the original query result. This is part of the data contract between the Mapper, the cache layer, and business code consuming the result.

## 1. When Does MyBatis Require Serializable?

Distinguish the cache mechanisms:

| Mechanism | How Stored Values Are Handled |
|---|---|
| Local cache of `SqlSession` | Typically keeps result references in session memory; does not inherently require entities to implement `Serializable` |
| Built-in second-level cache, XML `readOnly="false"` | Uses Java serialization for copying; the cached value graph must be compatible |
| Built-in second-level cache, XML `readOnly="true"` | Can return the same reference; main requirement is not mutating shared data |
| Custom cache or external integration | Follows that implementation's storage, encoding, and copying mechanism |

With the standard declaration:

```xml
<cache/>
```

`readOnly` defaults to `false`. A cache decorator performs serialization on write and deserialization on read to provide result copies.

Do not infer that “the query works in one session” means “the value satisfies the second-level cache contract.” Errors may surface only when pending cache changes are published at the end of a transaction or session.

## 2. Serializable Applies to the Entire Object Graph

Consider a result model:

```text
Result list
    |
    +-- ProductView
            +-- Long id
            +-- String name
            +-- BigDecimal price
            +-- CategoryView category
                    +-- Long id
                    +-- String name
```

If `ProductView` implements `Serializable` but `CategoryView` does not, serialization can still fail whenever a non-`null` `category` is encountered.

Java serialization traverses instance fields not excluded from serialization. Collection elements, map values, and nested referenced objects are all part of the graph to inspect.

Common types such as `String`, numeric wrappers, and `BigDecimal` support serialization. However, a custom property, a resource-managing object, or a collection holding an incompatible element can still cause the entire cached value to fail.

### 2.1. A Suitable Model for a Data-Reading Example

```java
package example.catalog;

import java.io.Serializable;
import java.math.BigDecimal;

public class ProductView implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private BigDecimal price;
    private CategoryView category;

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

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public CategoryView getCategory() {
        return category;
    }

    public void setCategory(CategoryView category) {
        this.category = category;
    }
}
```

```java
package example.catalog;

import java.io.Serializable;

public class CategoryView implements Serializable {
    private static final long serialVersionUID = 1L;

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

Both classes have implicit no-arg constructors and accessors for standard MyBatis JavaBean mapping. `serialVersionUID` states each class's declared serialization version; it does not make incompatible child fields serializable.

### 2.2. Arrays, Collections, and Maps Do Not Hide Element Errors

For example, an `ArrayList` itself is serializable, yet that does not guarantee everything inside it is:

```java
List<Object> values = new ArrayList<>();
values.add("Product name");
values.add(new Object()); // This object does not implement Serializable.
```

When serialization reaches the second element, it can throw `NotSerializableException`. Likewise, `Map<String, Object>` lets arbitrary types be inserted without enforcing a strict serialization contract.

For important cached data, strongly typed models are generally easier to control than an arbitrarily extended `Map<String, Object>` graph.

## 3. Cache Often Holds Mapped Results, Not Just the Mapper's Outer Return Type

When analyzing a Mapper method, inspect what the Executor actually puts into the cache. For regular queries, that is typically a list of mapped objects, even when the Mapper API returns a single object.

```java
ProductView findById(@Param("id") long id);
```

Having a return signature of `ProductView` does not mean checking only that class name suffices. Inspect every value in the mapped result and all child objects that `resultMap` can create.

This is especially important when `<association>`, `<collection>`, custom `TypeHandler` columns, or interface-typed properties are involved. The declared type may look simple while the runtime value is a different implementation type.

For instance, a `TypeHandler` returning a custom money object: successful JDBC mapping does not guarantee that object is suitable for storage in a read/write cache.

## 4. The Contract Is Stronger Than “Not Throwing an Exception”

A sound cache value must preserve data semantics across a store-and-retrieve round trip:

```text
Mapper result
    --> serialize
    --> store in cache
    --> deserialize
    --> usable result with identical business semantics
```

Properties to verify include:

- Business-required data fields are preserved.
- Nested relationships and collections still contain correct contents.
- Numeric types, temporal types, and special values are interpreted consistently.
- Business code does not rely on receiving the exact same Java instance on every read.
- Results do not depend on a closed connection, session, request, or resource.

A cache hit should yield data equivalent under the business contract to a cache miss under identical data conditions. If the two paths return different fields purely due to how serialization works, the application already has a contract bug even without an exception.

## 5. Why Is transient Not the Default Fix?

Suppose an awkward-to-serialize field is added and marked `transient`:

```java
public class ProductView implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private transient String displayLabel;
}
```

`displayLabel` is not saved by standard Java serialization as part of object state. After deserialization, that field can revert to its default value instead of keeping the label from the initial result.

If business logic or the UI requires `displayLabel`, cache misses and cache hits will behave differently. Adding `transient` merely to silence errors does not satisfy the data requirement.

`transient` fits when a field truly represents disposable auxiliary state with a consistent reconstruction rule. Resources such as JDBC connections, sessions, streams, or Spring services belong outside cached result models rather than being stuffed into entities and partially stripped with `transient`.

`static` fields are also not per-object state saved in the normal way. Do not use them to carry query data meant to accompany individual results.

## 6. readOnly and readWrite Are Two Different Usage Contracts

### 6.1. XML `readOnly="false"`: Copying in Second-Level Cache

```xml
<cache readOnly="false"/>
```

With the built-in cache, serialization keeps second-level cache retrievals from simply sharing a single mutable object. Two different sessions can receive two different Java objects with identical contents.

Do not use `==` to verify whether cached data is correct. Compare meaningful properties or use a proper `equals` contract on the model.

Nor should you assume every Mapper call receives an independent copy. The local cache can still return the same reference within a `SqlSession`, and the initial query can return the original result before it is published to the second-level cache.

### 6.2. XML `readOnly="true"`: Application Must Keep Data Immutable

```xml
<cache readOnly="true"/>
```

This mode can return the same reference to multiple readers. The benefit is avoiding default serialization copying overhead, while the responsibility to keep data unchanged rests on application code.

```java
ProductView product = mapper.findById(10L);
product.setName("Temporary display name");
```

If this object comes from a shared read-only cache region, mutating it can affect other readers without any SQL `UPDATE`.

Immutability must extend deep into child objects. A model with no setters that directly returns a mutable `List` still does not create a complete immutability contract. An unmodifiable list at the outer layer also does not make mutable elements inside immutable.

### 6.3. Annotation Attribute Name Has Opposite Polarity

When using annotations:

```java
@CacheNamespace(readWrite = true)
public interface ProductMapper {
    // Mapped statements.
}
```

`readWrite=true` expresses read/write mode; in XML, the matching intent is `readOnly=false`. Read the exact attribute name rather than copying the same boolean value between the two configuration styles.

Do not switch to a read-only cache solely to avoid `NotSerializableException` unless result mutation has been controlled across all caller code.

## 7. Values Can Change Before Publication

The second-level cache is coordinated with the transaction lifecycle. A newly read result can be held in a pending area before being stored into the shared cache.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    ProductView product = mapper.findById(10L);
    product.setName("Label only for this screen");

    session.commit();
}
```

The snippet has no statement updating the name in the database. Yet if the result object held for cache publication is mutated before that point, the value placed into cache can contain data mutated in Java.

Serialization does not verify whether each field still matches the SQL that ran. A completely `Serializable` model can still hold business-incorrect data.

Separate display or calculation DTOs from Mapper results whenever adding labels, translating names, masking data, or adjusting values per user. Shared cached data should have clear, stable semantics.

## 8. Lazy Loading, Proxies, and Object Graphs

A result using lazy loading may carry proxies or loading state managed by MyBatis. Do not assume every proxy is non-serializable, and do not assume successful serialization means all subsequent property accesses behave identically.

Verify realistic scenarios:

- Whether the object is cached before or after lazy properties are loaded.
- Whether the result is retrieved in another session or after the initial session closed.
- Whether accessing properties triggers extra SQL or requires appropriate restoration settings.
- Which proxy classes and child values actually exist in the runtime graph.

When the goal is caching stable lookup data, a DTO eagerly loaded with all required fields usually creates a clearer contract than a graph capable of firing queries later.

Do not load every relationship of a huge model just to cache it. Determine the sufficient dataset and design the SQL and `resultMap` accordingly.

## 9. serialVersionUID and Model Evolution

Declaring:

```java
private static final long serialVersionUID = 1L;
```

explicitly states the class's serialization version. Without it, Java computes a UID from class characteristics; certain code changes can render previously serialized data unreadable.

However, keeping UID at 1 does not guarantee every model change is safe. Adding or removing fields, changing data types, and altering business meaning can make old data invalid even if reading does not throw an error.

With the default in-memory cache, data normally does not survive process restarts. Yet when using external caches or storage outliving a single deployment, also consider data compatibility across application versions.

A deployment strategy may need to flush cache regions or version regions/keys when value contracts change. Do not treat `serialVersionUID` as a complete cache-data migration mechanism.

## 10. Round-Trip Testing Before Testing MyBatis

You can probe a sample graph with plain Java serialization to catch model errors early:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

public final class SerializationProbe {
    private SerializationProbe() {
    }

    public static Object roundTrip(Object value)
            throws IOException, ClassNotFoundException {
        byte[] bytes;

        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
             ObjectOutputStream output = new ObjectOutputStream(buffer)) {
            output.writeObject(value);
            output.flush();
            bytes = buffer.toByteArray();
        }

        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            return input.readObject();
        }
    }
}
```

Prepare a `ProductView` with a populated `category`, optional fields, and realistic collections, then pass the entire sample result list through `roundTrip`. Inspect the read-back contents, not merely whether the method threw an exception.

A data sample where all child properties are `null` can miss bugs. Include data covering mapping branches, collection elements, `TypeHandler` values, and fields potentially excluded via `transient`.

This plain Java test only checks serialization mechanics of the sample graph. It does not yet prove the Mapper, cache config, and MyBatis transaction lifecycle are right.

## 11. Verifying Cache Hits with a New Session

After checking the model, run an integration test with the real Mapper:

1. Use a namespace with `<cache readOnly="false"/>`, cache setting enabled, and statement allowing second-level caching.
2. Read a complete result in session A, then complete successfully to publish the pending entry.
3. Open an independent session B and read the same statement, SQL, and equivalent parameters.
4. Confirm B can hit the second-level cache by observing SQL execution.
5. Verify required fields, child relationships, and collections on B's result.

Session boundary example using MyBatis directly:

```java
try (SqlSession sessionA = sqlSessionFactory.openSession()) {
    ProductMapper mapperA = sessionA.getMapper(ProductMapper.class);
    ProductView loaded = mapperA.findById(10L);
    sessionA.commit();
}

try (SqlSession sessionB = sqlSessionFactory.openSession()) {
    ProductMapper mapperB = sessionB.getMapper(ProductMapper.class);
    ProductView cached = mapperB.findById(10L);

    System.out.println(cached.getCategory().getName());
    sessionB.commit();
}
```

The example assumes the product has a non-`null` `category`. In Spring Boot, create equivalent transaction boundaries so tests do not accidentally share the same session's local cache.

Also verify that mutating the result received from one second-level read does not alter another session's read result when using built-in read/write mode. This test requires genuinely independent sessions; two calls in the same session can still share a first-level reference.

## 12. Diagnosing Common Errors and Symptoms

| Symptom | Where to Check |
|---|---|
| `NotSerializableException` on transaction completion | Class named in root cause, elements and child objects in the result graph |
| Only certain records fail | Relationships or runtime property types present only on those records |
| Cache hit lacks a field present on cache miss | `transient` fields, custom serialization, or differently reconstructed state |
| Reads from two sessions have identical content yet `==` is `false` | Likely normal copying behavior of read/write cache |
| One reader mutates result and another sees changes | Read-only cache sharing references or code sharing objects in another layer |
| After deployment, old cached data cannot be read | Class compatibility, UID, classloader, and external cache lifetime |
| Errors appear only when accessing child properties | Lazy loading, proxies, or child values not tested in round-trip |

MyBatis may wrap serialization errors inside a cache or session-completion exception. Read down the cause chain to the actual offending class, rather than only fixing the Mapper method appearing at the top of the stack trace.

## 13. A Maintainable Cache Value Contract

A maintainable cached model contains only data needed for the query, is strongly typed, has no dependency on live resources, and follows consistent usage rules. When using read/write caching, the entire graph must support the active copying mechanism; when using read-only caching, code must uphold deep immutability of shared data.

Whenever a model or `resultMap` changes, revisit what data enters the cache and compare cache-miss vs. cache-hit behavior. Verifying both serializability and business semantics avoids situations where queries are right yet cached values come back missing, altered, or unexpectedly mutated.