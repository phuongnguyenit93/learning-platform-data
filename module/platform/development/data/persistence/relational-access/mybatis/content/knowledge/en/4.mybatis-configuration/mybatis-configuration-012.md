# Configuring Cache, Lazy Loading, and Local Cache Scope

## 1. Three Mechanisms to View Separately

A Mapper call does not always trigger a new query to the database. MyBatis can serve results from cache, and a property on a returned object might only be queried when the application accesses it.

In the **Configuration** chapter of the **MYBATIS** module, distinguish three mechanisms:

- **Local cache:** caches results for the current executor/session, also known as the first-level cache.
- **Second-level cache:** shares results across sessions per namespace or referenced cache when configured accordingly.
- **Lazy loading:** defers loading a relationship until accessed; this mechanism can issue additional SQL queries.

MyBatis lets Java applications write SQL explicitly and map results to objects. Configuring these three mechanisms affects when SQL executes, data freshness, query counts, and resource lifecycles. Therefore, settings cannot be chosen solely from a desire for "fewer SQL queries."

## 2. Comparison Table of Key Settings

| Setting or Declaration | Function | Common Value / Characteristic in Modern MyBatis 3 |
| --- | --- | --- |
| `cacheEnabled` | Permits use of configured second-level caches | Default `true`; does not create caches for Mappers automatically |
| `localCacheScope` | Retention scope of local cache | Default `SESSION`; can select `STATEMENT` |
| `<cache/>` | Declares cache for a Mapper namespace | Not created automatically just because `cacheEnabled` is true |
| `<cache-ref/>` | Uses another namespace's cache | Establishes shared scope and related invalidation |
| Statement `useCache` | Controls whether statement uses second-level cache | Standard selects default to `true` |
| Statement `flushCache` | Requests cache clearing on execution | Standard selects default to `false`; insert/update/delete default to `true` |
| `lazyLoadingEnabled` | Global default for lazy loading on supported relationships | Default `false` |
| `aggressiveLazyLoading` | Whether calling any method on proxy loads all lazy properties | Default `false` in modern MyBatis 3 |
| `lazyLoadTriggerMethods` | Method names that can trigger loading lazy properties | Defaults include `equals`, `clone`, `hashCode`, `toString` |
| `fetchType` on association/collection | Chooses `lazy` or `eager` for a specific relationship | Can override global default for that relationship |

For projects on older versions, verify defaults for your running version, especially lazy loading options. Declaring key decisions explicitly reduces reliance on defaults readers may overlook.

## 3. Local Cache: One Session May Not Re-Query

### 3.1. SESSION Scope

With configuration:

```xml
<settings>
  <setting name="localCacheScope" value="SESSION"/>
</settings>
```

Two calls sharing identical cache-key inputs within one session can reuse the result:

```java
try (SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    Product first = mapper.findById(1L);
    Product second = mapper.findById(1L);
}
```

With no cache-clearing operation in between and on an eligible execution path, the second call may not send new SQL down to JDBC.

The cache key is not just the method name. In standard queries, MyBatis includes information such as statement ID, generated SQL, parameters, row bounds, and relevant environment identifier. Thus, calling the same method with `id=1` and `id=2` does not collide just because the method name matches.

Local cache belongs to the session's executor, not a shared map across all `SqlSession` instances of the factory.

### 3.2. Mutable Results Can Be Reused

Within `SESSION` scope, reused results can return the same Java object reference:

```java
Product first = mapper.findById(1L);
first.setName("Modified only in memory");
Product second = mapper.findById(1L);
```

Applications should not assume `second` is always a fresh read from the database. Mutating objects in memory can affect results observed later in the same session.

Modifying Java properties also does not generate an UPDATE statement. MyBatis does not track and sync object mutations like the dirty-checking model of some ORMs.

Keeping sessions short-lived and avoiding arbitrary mutation of reused result objects keeps the blast radius easy to manage.

### 3.3. When Local Cache Is Cleared

In standard MyBatis flows, write operations clear local cache; commit, rollback, and closing the session also handle cache state per lifecycle. You can explicitly call:

```java
session.clearCache();
```

This call clears the session's local cache. It does not clear second-level caches or external caching systems.

On select queries, `flushCache="true"` can also request cache clearing according to statement execution rules.

## 4. STATEMENT Scope and Its Limits

```xml
<settings>
  <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

With `STATEMENT`, MyBatis does not retain local cache across independent statement calls the way `SESSION` does. Caching structures may still operate internally while processing a single query, such as coordinating nested queries; do not interpret `STATEMENT` as "zero cache structures exist inside the engine."

### When Should You Consider STATEMENT?

- A unit of work genuinely must avoid sharing local results between independent queries.
- You want to limit the impact of mutable objects returned repeatedly within one session.
- You need to observe actual query counts clearly in a configuration test.

Changing this scope can increase database round-trips. Do not use it as a substitute for fixing overly long-lived sessions or unclear query design.

### STATEMENT Does Not Guarantee the Freshest Data

Two other layers still affect what data is read:

1. Second-level cache if the statement is served from that cache.
2. Transaction isolation level or database snapshot.

Even when SQL is genuinely re-sent, a transaction with a repeatable snapshot still reads state from that snapshot. Local cache scope does not alter isolation levels or start a new transaction.

## 5. Second-Level Cache Must Be Declared per Namespace

### 5.1. Enabling Globally and Declaring a Cache Are Two Steps

The setting:

```xml
<setting name="cacheEnabled" value="true"/>
```

permits MyBatis to use configured second-level caches. To give a Mapper its own cache, declare:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
  <cache/>
  <!-- resultMaps and statements. -->
</mapper>
```

Conversely, `cacheEnabled=false` disables second-level cache usage across that configuration, yet does not disable the session's local cache.

A single factory can have Mappers with caches and Mappers without caches. Never assume "second-level cache is active across the entire app" simply from seeing the global setting.

### 5.2. Common Cache Attributes

Example with explicit choices:

```xml
<cache eviction="LRU"
       size="256"
       flushInterval="60000"
       readOnly="false"/>
```

| Attribute | Meaning |
| --- | --- |
| `eviction="LRU"` | Selects least-recently-used eviction policy |
| `size="256"` | Limits entry count per cache mechanism, not 256 bytes or 256 SQL rows |
| `flushInterval="60000"` | Refresh interval in milliseconds |
| `readOnly="false"` | Default read/write cache mode using serialization-based copying |

`<cache/>` by default uses options such as LRU, 1024 entries, and read/write mode; it does not have periodic expiration unless `flushInterval` is specified.

`flushInterval` should not be mistaken for a background scheduler guaranteeing data refreshes at exact intervals regardless of access. The cache checks elapsed time along its operational path; it is not a system-wide staleness SLA.

### 5.3. readOnly Describes Cache Usage, Not Transactions

With the default `readOnly=false`, cached results must support serialization; result classes and related object graphs must satisfy that requirement.

With `readOnly=true`, the cache may return shared references to the same cached objects. Applications must treat returned objects as read-only and never mutate shared objects or structures.

This option does not forbid a Mapper from running UPDATEs and does not turn the connection into a read-only transaction. "Read-only" here describes how cached objects are consumed.

## 6. Second-Level Cache Example for Product Data

### 6.1. Serializable Result Object

```java
package com.example.domain;

import java.io.Serializable;

public class Product implements Serializable {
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

This is a flat object with serializable fields, convenient for observing caching without mixing lazy relationships into the same example.

Mapper:

```java
package com.example.persistence;

import com.example.domain.Product;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    int rename(@Param("id") long id, @Param("name") String name);
}
```

### 6.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.ProductMapper">
  <cache eviction="LRU" size="256" readOnly="false"/>

  <resultMap id="productResult" type="com.example.domain.Product">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <select id="findById" resultMap="productResult" useCache="true">
    SELECT id, name
    FROM product
    WHERE id = #{id}
  </select>

  <update id="rename" flushCache="true">
    UPDATE product
    SET name = #{name}
    WHERE id = #{id}
  </update>
</mapper>
```

Illustrative schema and data:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

INSERT INTO product (id, name) VALUES (1, 'Keyboard');
```

`rename` requests cache flushing and modifies data in this namespace. Second-level cache changes also coordinate with MyBatis's transaction lifecycle—calling a write method does not instantly switch every active session onto the new state.

### 6.3. Observing Across Two Consecutive Sessions

```java
try (SqlSession firstSession = factory.openSession()) {
    Product first = firstSession
        .getMapper(ProductMapper.class)
        .findById(1L);

    if (first == null) {
        throw new IllegalStateException("Missing sample data");
    }
    firstSession.commit();
}

try (SqlSession secondSession = factory.openSession()) {
    Product second = secondSession
        .getMapper(ProductMapper.class)
        .findById(1L);

    System.out.println(second.getName());
}
```

Committing the first session creates a clear completion point to observe caching in the plain MyBatis example. Under matching conditions, the second session can receive the result from the second-level cache without re-sending SQL.

In MyBatis, second-level cache state is transaction-coordinated: cached entries or flush requests are applied at appropriate commit/rollback and session-close boundaries. Never treat a query inside an unfinished write session as safely published to other sessions.

In Spring, let the integration layer manage session/transaction lifecycle; do not copy manual commit calls onto `SqlSessionTemplate`.

## 7. useCache, flushCache, and clearCache Are Not Synonyms

| Option | Primary Effect | What Must Not Be Inferred |
| --- | --- | --- |
| `useCache="false"` on select | Skips second-level cache for that query | That local cache is disabled |
| `flushCache="true"` | Requests clearing related caches per execution flow | That all application caches or all namespaces are cleared |
| `session.clearCache()` | Clears the session's local cache | That second-level cache is cleared or transaction snapshot changes |
| `cacheEnabled=false` | Disables second-level cache usage across configuration | That sessions no longer have local cache |
| `localCacheScope=STATEMENT` | Avoids retaining local cache across independent statements like SESSION | That second-level cache is disabled |

To verify whether a read genuinely reaches JDBC, inspect local cache, second-level cache, and SQL logs together. Simply setting `useCache=false` and calling twice inside one `SESSION`-scoped session may not yield the evidence you expect.

Never use cache flags mechanically for locking queries. With `SELECT ... FOR UPDATE`, serving a cached result cannot replace database row locking; such queries need dedicated settings and lifecycles ensuring SQL executes as required.

## 8. Namespaces Do Not Automatically Track All Related Tables

Suppose `ProductMapper` and `AdminProductMapper` both query table `product`, each with its own namespace cache. An UPDATE in `AdminProductMapper` does not cause MyBatis to parse every SELECT across other namespaces to invalidate caches referencing that table.

One option when you truly want a shared cache scope is:

```xml
<mapper namespace="com.example.persistence.AdminProductMapper">
  <cache-ref namespace="com.example.persistence.ProductMapper"/>
  <!-- Admin Mapper statements. -->
</mapper>
```

`cache-ref` makes related statements share the referenced cache, thereby sharing invalidation scope appropriately. This remains an architectural decision: overly broad sharing causes frequent cache invalidation.

Changes from other applications, direct SQL tools, or separate services also do not automatically send invalidation notices to MyBatis caches across JVMs. Default in-process caching does not become a distributed cache simply because multiple instances share one database.

Choose caching for read-heavy data with clear update policies and acceptable staleness by design. For data requiring strict freshness, evaluate individually instead of enabling caches across all Mappers by default.

## 9. Lazy Loading Means Deferring Relationship Queries

Lazy loading typically appears when an `association` or `collection` is mapped using a nested select. MyBatis can return the parent object first, then query the related object when its getter or a trigger method is invoked.

For example, a customer has an address. The customer query returns `id`, `name`, and `address_id`; the `address` relationship loads via a separate statement.

```mermaid
sequenceDiagram
    participant A as Application
    participant M as MyBatis
    participant D as Database
    A->>M: findCustomerById(10)
    M->>D: SELECT customer and address_id
    D-->>M: Customer row
    M-->>A: Lazy-capable Customer
    A->>M: customer.getAddress()
    M->>D: SELECT address if unloaded or served from cache
    D-->>M: Address row
    M-->>A: Address
```

Lazy loading does not split an arbitrary column of the same SELECT into a separate load. If the root SELECT already selects that column, its value was already returned by that query. The mechanism requires a relationship mapping and a supplemental loading statement.

## 10. Lazy Association Example

### 10.1. JavaBean Classes

```java
package com.example.domain;

public class Address {
    private Long id;
    private String line;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getLine() { return line; }
    public void setLine(String line) { this.line = line; }
}
```

```java
package com.example.domain;

public class Customer {
    private Long id;
    private String name;
    private Address address;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }
}
```

The example classes are non-final and follow JavaBean conventions suited to lazy-loading proxies. The runtime must also provide the proxy library required by your MyBatis version.

Mapper:

```java
package com.example.persistence;

import com.example.domain.Address;
import com.example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findCustomerById(@Param("id") long id);
    Address findAddressById(@Param("id") long id);
}
```

### 10.2. Mapper XML Without Second-Level Cache

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="addressResult" type="com.example.domain.Address">
    <id property="id" column="id"/>
    <result property="line" column="address_line"/>
  </resultMap>

  <resultMap id="customerResult" type="com.example.domain.Customer">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <association property="address"
                 javaType="com.example.domain.Address"
                 column="address_id"
                 select="findAddressById"
                 fetchType="lazy"/>
  </resultMap>

  <select id="findCustomerById" resultMap="customerResult">
    SELECT id, name, address_id
    FROM customer
    WHERE id = #{id}
  </select>

  <select id="findAddressById" resultMap="addressResult">
    SELECT id, address_line
    FROM address
    WHERE id = #{id}
  </select>
</mapper>
```

Illustrative schema:

```sql
CREATE TABLE address (
    id BIGINT PRIMARY KEY,
    address_line VARCHAR(200) NOT NULL
);

CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    address_id BIGINT REFERENCES address(id)
);

INSERT INTO address (id, address_line)
VALUES (100, 'District 1, Ho Chi Minh City');

INSERT INTO customer (id, name, address_id)
VALUES (10, 'Lan', 100);
```

`column="address_id"` takes the value from the customer row and passes it to the nested select. `fetchType="lazy"` selects lazy loading for this relationship even when the global setting disables lazy loading.

Omitting second-level cache on the example Mapper lets us observe when the address query runs without mixing proxy serialization and lazy graphs into the same experiment.

### 10.3. Observing Within an Active Session

```java
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    Customer customer = mapper.findCustomerById(10L);
    if (customer == null) {
        throw new IllegalStateException("Missing sample customer");
    }

    System.out.println(customer.getName());
    String line = customer.getAddress().getLine();
    System.out.println(line);
}
```

With `aggressiveLazyLoading=false` and no intervening trigger call, reading `name` does not intend to load `address`; accessing `getAddress()` triggers loading that relationship.

The sample keeps relationship reads within the session scope so boundaries stay clear. If a lazy object escapes the session, do not assume subsequent queries still participate in the original transaction. Some MyBatis lazy-loading paths can open a fresh execution when the initial session is gone; that is not a seamless continuation of the original snapshot or transaction.

## 11. Global Settings and Lazy-Trigger Behavior

An explicit group of settings:

```xml
<settings>
  <setting name="cacheEnabled" value="true"/>
  <setting name="localCacheScope" value="SESSION"/>
  <setting name="lazyLoadingEnabled" value="false"/>
  <setting name="aggressiveLazyLoading" value="false"/>
  <setting name="lazyLoadTriggerMethods"
           value="equals,clone,hashCode,toString"/>
</settings>
```

Place these settings in `mybatis-config.xml` before sections like `environments` and `mappers`. Register `ProductMapper` and `CustomerMapper` resources per your application's classpath layout; initialize the factory and seed data for your test environment.

In the example, only the relationship with `fetchType="lazy"` is opted into lazy loading. If `lazyLoadingEnabled=true` is set, nested selects without an explicit choice inherit that global default. `fetchType="eager"` lets you request eager loading for a specific relationship.

### aggressiveLazyLoading

When aggressive lazy loading is enabled, calling any method on the proxy can load every lazy property on the object. Thus, you cannot verify "address is only queried when the address getter is called" while running a mode where unrelated method calls trigger loading everything.

### lazyLoadTriggerMethods

Even when aggressive lazy loading is off, methods in the trigger list can still trigger loading lazy properties. A common example is:

```java
System.out.println(customer);
```

Printing the object may invoke `toString`, shifting query timing before the tester explicitly calls `getAddress()`.

Debuggers, loggers, and JSON serializers can also invoke methods or getters. When counting SQL statements, account for tools inspecting the object, not just business lines you focus on.

Changing the trigger list does not stop serializer getter access and does not solve N+1. Returned data structures must still reflect which relationships truly need loading.

## 12. Lazy Loading, Cache, and the N+1 Problem

Suppose a list query returns 50 customers and rendering code reads each customer's address. A nested select can issue one list query followed by many individual address queries.

Local cache can reduce queries if many customers share the same address and cache-key inputs match within scope. Second-level cache can also help when configured. Yet cache hits must never be taken as proof that a design avoids N+1 generally.

Design options to consider include:

- Use joins and suitable `resultMap` when parent and related data are needed together.
- Query a batch of related keys and stitch results in a controlled manner.
- Use DTOs containing only the data required by the screen or API.
- Keep lazy loading for relationships rarely accessed, verified by measuring actual query counts.

Switching a nested select's `fetchType` from lazy to eager does not magically collapse multiple SQL queries into one join. It mainly shifts when loading occurs; query shape must be designed explicitly.

## 13. How to Verify Each Mechanism Without Interference from Others

| Objective | How to Structure Observation | What Easily Skews Conclusions |
| --- | --- | --- |
| Local cache `SESSION` | Same session, identical inputs, no flush in between | Second-level cache already populated or wrong log level |
| Local cache `STATEMENT` | Configured at bootstrap; repeat independent statement calls | Still receiving results from second-level cache |
| Second-level cache | First session finishes properly, second session reads same data | First session didn't commit/publish cache or namespace lacks `<cache/>` |
| Invalidation after update | Commit write operation, verify from fresh read scope | Reading from long-lived session's local cache or stale snapshot |
| Lazy loading | Avoid printing/serializing before checkpoint, call getter inside session | `toString`, debugger, or aggressive loading triggering early |
| N+1 | Count queries across a dataset with distinct foreign keys | Fixture too small or duplicate keys let cache mask query count |

To isolate a local cache experiment, use a test configuration with second-level cache disabled upfront or a Mapper without `<cache/>`. Never flip settings on a shared configuration between live requests to simulate different modes.

To test rollback, perform an uncommitted write, roll back, and verify from an independent scope. Seeing a cache miss or an UPDATE log line alone does not prove changes were committed.

In Spring Boot integration, session scope is tied to framework-managed transactions. Verify the actual transaction boundary, factory, and Mapper before comparing query counts against plain MyBatis examples.

## 14. Misconceptions to Eliminate

| Claim | Accurate Understanding |
| --- | --- |
| "cacheEnabled=false disables all caching." | It does not disable session local cache. |
| "useCache=false guarantees every call hits the database." | Local cache and other layers still apply. |
| "STATEMENT guarantees always reading the latest data." | Second-level cache and isolation levels can still affect results. |
| "Two namespaces reading the same table automatically flush each other." | MyBatis does not infer table dependencies for cross-namespace invalidation. |
| "readOnly=true forbids UPDATE." | It describes how cached data is used, not connection write permissions. |
| "Lazy loading always runs only on the exact relationship getter." | Trigger methods, aggressive loading, and object-inspection tools can trigger early. |
| "Eager nested select fixes N+1." | Loading timing changes, yet SQL query count can remain high. |
| "Closing a session and reading lazily stays in the old transaction." | Supplemental execution, if it happens, cannot be assumed to preserve the original transaction/snapshot. |
| "Default cache is shared across all application instances." | Multi-process sharing requires a distributed cache and dedicated integration. |

## 15. Reinforcement Exercises

### Exercise 1: Distinguishing Two Cache Levels

A Mapper has no `<cache>`, yet calling the same query twice in one session logs only one SQL statement. Can you conclude second-level cache is active?

**Hint:** no. `SESSION`-scoped local cache explains this; check scope and cache declarations before concluding.

### Exercise 2: Checking Data Freshness

Switching to `STATEMENT` still returns old data inside a transaction with a stable snapshot. Should you immediately conclude the setting has no effect?

**Hint:** not yet. Check whether SQL was actually sent, whether second-level cache participated, and which isolation level the database is enforcing.

### Exercise 3: Finding an Early Query Trigger

Aggressive loading is off, yet adding a print line on `customer` causes the address query to run before the expected getter. Explain why.

**Hint:** `toString` is in the default trigger list. Printing the object can trigger loading lazy relationships.

### Exercise 4: Evaluating Cross-Namespace Invalidation

An admin Mapper renames a product; a lookup Mapper with its own cache still returns the old name. Why is reading the same `product` table insufficient to synchronize caches automatically?

**Hint:** caches are scoped per namespace/cache reference, not by a MyBatis-inferred table dependency graph. Redesign cache scope or policy appropriately.

### Exercise 5: Distinguishing Object Mutation from Database Update

Read a `Product`, call `setName`, read again in the same session, and see the new name. Can you claim the database was updated?

**Hint:** no. You may simply be observing the same object instance from local cache. Run an appropriate write statement, finalize the transaction, and verify from an isolated scope.

## 16. Configuration Principles to Keep

Choose local cache scope according to unit-of-work needs; enable second-level cache only on namespaces with clear freshness and invalidation policies. Distinguish cache config flags from actual cached state.

Choose lazy or eager loading based on relationship usage and SQL query shape. Account for accesses made by loggers, debuggers, and serializers, and count queries on datasets capable of exposing N+1.

Caching and lazy loading do not replace transaction design. Session lifecycle, commit/rollback timing, and database isolation still govern much of the data an application actually sees.