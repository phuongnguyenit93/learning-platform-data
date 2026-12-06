# Distinguishing `resultType` from the Outer Collection Type

In MyBatis, `resultType` describes the data type of **a single mapped result**, whereas `List`, `Set`, an array, or a wrapper supported by the Mapper describes how Java receives the result collection. Therefore, a method returning `List<CustomerRow>` typically uses `resultType="com.example.customer.CustomerRow"`, not `resultType="java.util.List"`.

This lesson belongs to the **Result Mapping** chapter of the **MYBATIS** module. When writing SQL explicitly and mapping back to Java, you must separate two layers: the shape of the mapped result object and the shape of the Mapper method's return value. This distinction helps correctly use `resultType`, `resultMap`, scalars, Maps, collections, and result iteration via `SqlSession`.

## 1. Two Layers to Distinguish

For a query returning three customers:

```text
ResultSet from JDBC
├── customer row A
├── customer row B
└── customer row C
```

MyBatis can map this into:

```text
Result mapping layer
├── CustomerRow A
├── CustomerRow B
└── CustomerRow C

Return value layer
└── List<CustomerRow>
    ├── A
    ├── B
    └── C
```

In the standard flat case:

- `CustomerRow` is the object type receiving each row's data.
- `List<CustomerRow>` is the collection holding the mapped results.

Configuration:

```xml
<select id="findActive"
        resultType="com.example.customer.CustomerRow">
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Mapper signature:

```java
List<CustomerRow> findActive();
```

These are not conflicting declarations. They describe two different layers.

With a `resultMap` containing nested relationships, multiple SQL rows can also be merged into a single object graph. In that case, you cannot assert that the SQL row count always equals the outer collection element count. The principle of separating the mapped object type from the outer collection still holds.

## 2. Baseline Example with `CustomerRow`

### 2.1. Schema and data

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO customer (id, full_name, status)
VALUES (101, 'Nguyễn Linh', 'ACTIVE');

INSERT INTO customer (id, full_name, status)
VALUES (102, 'Trần An', 'ACTIVE');

INSERT INTO customer (id, full_name, status)
VALUES (103, 'Lê Bình', 'INACTIVE');
```

### 2.2. Type of a single result

```java
package com.example.customer;

public class CustomerRow {
    private Long id;
    private String fullName;
    private String status;

    public CustomerRow() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 2.3. Mapper returning a single object or a list

```java
package com.example.customer;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerRow findById(@Param("id") Long id);

    List<CustomerRow> findActive();
}
```

### 2.4. Two statements sharing the same `resultType`

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <select id="findById"
            resultType="com.example.customer.CustomerRow">
        SELECT id, full_name AS fullName, status
        FROM customer
        WHERE id = #{id}
    </select>

    <select id="findActive"
            resultType="com.example.customer.CustomerRow">
        SELECT id, full_name AS fullName, status
        FROM customer
        WHERE status = 'ACTIVE'
        ORDER BY id
    </select>
</mapper>
```

Both statements map data into `CustomerRow`. The method signature decides whether the caller receives one object or many objects.

The example uses the `fullName` alias to clarify the Java property name. If the project enables `mapUnderscoreToCamelCase` and allows auto-mapping, you can use the column label `full_name` directly to match `fullName`.

### 2.5. Usage

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    CustomerRow one = mapper.findById(101L);
    List<CustomerRow> active = mapper.findActive();

    System.out.println(one.getFullName());
    System.out.println(active.size());
}
```

The example assumes `SqlSessionFactory`, DataSource, and Mapper are configured. With the sample data, the first query retrieves customer `101`; the second receives two elements.

## 3. Result Multiplicity Is Part of the Mapper Contract

For standard flat results:

| Method signature | No results | One result | Multiple results |
| --- | --- | --- | --- |
| `CustomerRow find...()` | Usually returns `null` | Returns the object | Raises an error for receiving more than one result |
| `List<CustomerRow> find...()` | Empty list | One-element list | Multi-element list |

In core MyBatis, querying for a single object when multiple results exist throws `TooManyResultsException`. When using an integration framework, the exception may be wrapped or translated by the framework's mechanism.

A method returning `CustomerRow` does not automatically add `LIMIT 1`, pick the first row, or make the SQL condition unique.

Questionable design example:

```java
CustomerRow findActive();
```

if the SQL is:

```sql
SELECT id, full_name AS fullName, status
FROM customer
WHERE status = 'ACTIVE';
```

Multiple customers can be active at once. Return a collection if that is the query's meaning. If business logic genuinely expects one customer, define uniqueness criteria or an explicitly ordered single-result selection in SQL.

## 4. Why `resultType="java.util.List"` Is Usually Wrong

A configuration like:

```xml
<select id="findActive" resultType="java.util.List">
    SELECT id, full_name, status
    FROM customer
    WHERE status = 'ACTIVE'
</select>
```

does not mean "collect the rows into a List of customers." It declares `List` at the result-object-type layer, where the type receiving row columns belongs.

The consequence can be an unusable mapping or a runtime error, depending on the execution path and result type. The core issue is that MyBatis has not been told about a `CustomerRow` to receive `id`, `fullName`, and `status`.

Do not write Java generic syntax in `resultType` either:

```xml
resultType="java.util.List<com.example.customer.CustomerRow>"
```

`resultType` needs a type name or alias that MyBatis can resolve. It is not a place for declaring Java generic syntax.

The right configuration for a method returning `List<CustomerRow>` is:

```xml
resultType="com.example.customer.CustomerRow"
```

or a `resultMap` whose `type` is `CustomerRow`.

## 5. With `resultMap`, the Same Principle Applies

If explicit mapping is needed:

```xml
<resultMap id="customerRowResult"
           type="com.example.customer.CustomerRow"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="full_name" property="fullName"/>
    <result column="status" property="status"/>
</resultMap>

<select id="findActive"
        resultMap="customerRowResult">
    SELECT id, full_name, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

The signature remains:

```java
List<CustomerRow> findActive();
```

`type` of `resultMap` is the mapped object type. Do not change it to `List` just because the Mapper returns a list.

For a single statement, choose either `resultType` or `resultMap` instead of declaring two competing contracts. `resultType` is concise for auto-mappable results; `resultMap` is useful when describing column names, nested structures, constructors, or custom conversions.

## 6. Scalars Also Have Element Types and Containers

Not every result is a multi-property POJO.

### 6.1. A list of IDs

Mapper:

```java
List<Long> findActiveIds();
```

XML:

```xml
<select id="findActiveIds" resultType="long">
    SELECT id
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

One mapped result is a `Long` value. The outer collection is `List<Long>`.

`long` here is a type alias provided by MyBatis, not an instruction to collapse the whole list into a single number.

### 6.2. A count value

Mapper:

```java
long countActive();
```

XML:

```xml
<select id="countActive" resultType="long">
    SELECT COUNT(*)
    FROM customer
    WHERE status = 'ACTIVE'
</select>
```

A `COUNT(*)` query without `GROUP BY` typically produces one row holding the count value, even when no customers match the condition. The Mapper receives a scalar, with no collection needed.

### 6.3. Multi-group aggregate results

If SQL has:

```sql
SELECT status, COUNT(*) AS customer_count
FROM customer
GROUP BY status;
```

then each result contains a status and a count. You can use a DTO like `StatusCount`, and the Mapper returns `List<StatusCount>`.

Do not use `resultType="long"` just because one of the columns is a count if you need the remaining columns as well. The result object type must accurately describe the projection.

## 7. `Map` Has Two Very Different Meanings

### 7.1. A Map representing one row

Mapper:

```java
Map<String, Object> findRawById(@Param("id") Long id);
```

XML:

```xml
<select id="findRawById" resultType="map">
    SELECT id, full_name, status
    FROM customer
    WHERE id = #{id}
</select>
```

In this case, one `Map` represents the columns of one row:

```text
Map of one customer
├── id
├── full_name
└── status
```

Keys depend on column labels and related JDBC/MyBatis behavior. Do not assume enabling snake-case conversion automatically converts all Map keys to camelCase.

If SQL returns multiple rows while the method intends to receive a single-row Map and does not use `@MapKey` indexing, it does not automatically become a Map holding all customers.

### 7.2. A list of Maps, each Map being one row

Mapper:

```java
List<Map<String, Object>> findRawActive();
```

XML still uses:

```xml
<select id="findRawActive" resultType="map">
    SELECT id, full_name, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Here:

```text
resultType = map
return type = List<Map<String, Object>>
```

The outer container is a list. Each inner element is a Map of one row.

### 7.3. A Map indexed by a property using `@MapKey`

A Mapper can use:

```java
import org.apache.ibatis.annotations.MapKey;

@MapKey("id")
Map<Long, CustomerRow> indexActive();
```

XML:

```xml
<select id="indexActive"
        resultType="com.example.customer.CustomerRow">
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

This time, one mapped result is `CustomerRow`, while the outer Map uses the `id` property for indexing:

```text
Map<Long, CustomerRow>
├── 101 -> Linh's CustomerRow
└── 102 -> An's CustomerRow
```

`@MapKey("id")` points to the property on the mapped object, not arbitrarily to a table column name.

### 7.4. `@MapKey` does not automatically group multiple values per key

If multiple objects share the same key, an ordinary Map cannot retain multiple independent values under that key; a later entry may replace an earlier one.

Therefore, `@MapKey("status")` does not automatically produce `Map<String, List<CustomerRow>>` grouping customers by status.

If you need to group multiple customers, retrieve the list and group explicitly:

```java
Map<String, List<CustomerRow>> grouped = mapper.findActive()
    .stream()
    .collect(Collectors.groupingBy(CustomerRow::getStatus));
```

Here grouping is performed by Java after the Mapper returns the list, not by `resultType`.

## 8. `Set` and Arrays Are Containers, Not Column Mapping Types

Signatures like these still require the result object type to be `CustomerRow`:

```java
Set<CustomerRow> findActiveSet();
CustomerRow[] findActiveArray();
```

The corresponding statements can use the same projection and:

```xml
resultType="com.example.customer.CustomerRow"
```

MyBatis maps the results and then converts them into the return shape supported by the Mapper.

Note regarding `Set`:

- Whether two elements are considered duplicates depends on `equals` and `hashCode` of the element type.
- A POJO using only `Object`'s default implementation does not automatically treat two objects with the same `id` as equal.
- Do not assume a `Set` collection preserves SQL ordering.
- Using `Set` does not replace selecting the right data with SQL, `DISTINCT`, or an appropriate mapping structure.

With `List`, receiving results in query order does not mean SQL guaranteed a stable order. If order is part of the business contract, declare an appropriate `ORDER BY`.

Not every arbitrary wrapper is automatically supported by MyBatis. An external library's pagination type or a custom wrapper requires an integration adapter or conversion step; changing the return type alone while leaving configuration unchanged is not enough.

## 9. `Cursor<T>` Still Has Result Type `T`

To iterate results via a cursor:

```java
Cursor<CustomerRow> scanActive();
```

XML:

```xml
<select id="scanActive"
        resultType="com.example.customer.CustomerRow">
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Each object read from the cursor is still a `CustomerRow`.

Resource lifecycle must be preserved properly:

```java
try (SqlSession session = sqlSessionFactory.openSession();
     Cursor<CustomerRow> cursor = session
         .getMapper(CustomerMapper.class)
         .scanActive()) {

    for (CustomerRow customer : cursor) {
        System.out.println(customer.getId());
    }
}
```

This example requires adding the `scanActive` method to the Mapper and importing `org.apache.ibatis.cursor.Cursor`.

Do not close `SqlSession` first and return an uniterated cursor to the caller. A cursor depends on JDBC resources and an open session. Choosing `Cursor` also does not automatically ensure all drivers stream data the same way or use the same memory footprint; fetch size and driver behavior must be checked separately.

`Stream<CustomerRow>` should not be treated as a drop-in automatic replacement for `Cursor<CustomerRow>` in core MyBatis. If a project has a mechanism supporting `Stream`, follow that specific integration's rules.

## 10. Collections Inside Objects Differ from Outer Collections

Suppose one customer has multiple addresses:

```text
List<CustomerDetail>             outer collection
└── CustomerDetail
    ├── id
    └── addresses                collection inside object
        ├── AddressRow
        └── AddressRow
```

These two collections are configured in different places:

| Component | Where is it described? |
| --- | --- |
| Outer list of customers | Mapper return type `List<CustomerDetail>` |
| Customer object | `type` of root `resultMap` |
| One customer's list of addresses | `<collection property="addresses">` |
| One address inside the list | `ofType` on `<collection>` or a child resultMap |

Example mapping structure:

```xml
<resultMap id="customerDetailResult"
           type="com.example.customer.CustomerDetail"
           autoMapping="false">
    <id column="customer_id" property="id"/>

    <collection property="addresses"
                ofType="com.example.customer.AddressRow"
                notNullColumn="address_id">
        <id column="address_id" property="id"/>
        <result column="address_city" property="city"/>
    </collection>
</resultMap>
```

This snippet assumes `CustomerDetail` has properties `id` and `addresses`, and `AddressRow` has properties `id` and `city` with appropriate readability/writability. The query's projection must provide labels `customer_id`, `address_id`, and `address_city`.

The outer Mapper can be:

```java
List<CustomerDetail> findCustomersWithAddresses();
```

If one customer appears in two joined rows because they have two addresses, the identifier declarations in `resultMap` help MyBatis recognize the object to build the result structure. The customer list size does not necessarily equal the SQL row count.

`ofType` is not the Mapper's outer collection type. In the example, it describes an `AddressRow` inside the `addresses` property.

## 11. With Annotations, Generic Types Still Need Clarity

An annotation-based Mapper can declare:

```java
@Select("""
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
    """)
List<CustomerRow> findActive();
```

MyBatis can infer the result type from the method contract in typical cases. Concrete generic declarations make the contract clearer:

```java
List<CustomerRow> findActive();
```

compared to a raw type:

```java
List findActive();
```

Raw types strip element type information from the signature and force readers or the mapper to rely on other sources. Avoid using them as a "flexible" shortcut for queries with concrete contracts.

Text blocks in the example require a Java version supporting that syntax. `@Select` must also be imported when using annotations.

Do not place both SQL annotations and XML for the same statement when doing so causes duplicate registration. Whichever form you choose, the principle of element type vs. outer container remains the same.

## 12. `SqlSession` Exposes Both Layers Very Clearly

When invoking directly:

```java
CustomerRow one = session.selectOne(
    "com.example.customer.CustomerMapper.findById",
    Map.of("id", 101L)
);

List<CustomerRow> many = session.selectList(
    "com.example.customer.CustomerMapper.findActive"
);
```

Both `findById` and `findActive` still use result type `CustomerRow`. The difference lies in the API receiving one versus multiple results.

Do not call `selectOne` for a multi-result query expecting it to wrap a list automatically. Do not declare a statement with `resultType="List"` just because the caller invokes `selectList`.

When using a Mapper interface, MyBatis chooses the appropriate invocation from the method signature, sparing business code from writing string statement IDs. That does not remove the requirement to keep SQL, result types, and signatures consistent.

## 13. Common Mistakes

| Symptom or configuration | Misconception | Fix |
| --- | --- | --- |
| Mapper returns `List<CustomerRow>`, XML uses `resultType="List"` | Outer container type used as each result's type | Use `CustomerRow` or a `resultMap` with matching `type` |
| Mapper returns one `CustomerRow` but SQL has many customers | Assuming MyBatis takes the first row | Switch contract to a collection or make SQL return one intended row |
| `List<Long>` while SQL returns multiple needed columns | Looking only at the first numeric column | Choose a DTO describing the entire projection |
| `Map<String, Object>` while wanting multiple rows | Confusing single-row Map with multi-object indexed Map | Use `List<Map<...>>` or `@MapKey` with matching contract |
| Using `@MapKey("status")` and losing customers | Expecting Map to group values sharing a key | Fetch a list and group, or use an explicit processing structure |
| `Set` still has two objects with the same ID | Expecting `Set` to know database keys | Check `equals`/`hashCode` and query intent |
| `Cursor` fails after service returns | Session closed before iteration | Manage session and cursor lifecycles in the same scope |
| Joined list has fewer elements than SQL rows | Confusing SQL rows with root object count | Inspect nested `resultMap` and object identity |

Also distinguish an empty list from elements with `null` properties. A list with no elements can be a valid filter outcome; a property that should hold data yet is `null` may be a column name, alias, or mapping configuration bug.

Caching, batching, and transactions do not turn `resultType` from an element type into an outer collection. However, session and transaction lifecycles do affect how `Cursor` or result-reading resources are used.

## 14. Testing the Return Contract

Mapper tests should verify both the outer shape and the inner data.

With the sample data:

```java
CustomerRow one = mapper.findById(101L);
assertNotNull(one);
assertEquals(Long.valueOf(101L), one.getId());
assertEquals("Nguyễn Linh", one.getFullName());

List<CustomerRow> active = mapper.findActive();
assertEquals(2, active.size());
assertEquals(Long.valueOf(101L), active.get(0).getId());
assertEquals(Long.valueOf(102L), active.get(1).getId());

assertNull(mapper.findById(999L));
```

This JUnit verification snippet needs fixtures, a real Mapper, and the test suite's `SqlSession` lifecycle or Spring context. Order is asserted because the example SQL includes `ORDER BY id`.

Cases worth having when the project uses the corresponding shapes:

- No data: single result returns `null`, list returns empty per standard contract.
- Single result: all important properties mapped.
- Multiple results: exact element count and SQL-defined order.
- `@MapKey`: all keys present and each key points to the right object; no unintended duplicate keys.
- Scalar: type and value match the projection.
- Nested relationships: exact root object count and exact element counts in each child collection.
- Cursor: iterate while session is open and close resources properly.

Mocking the Mapper does not prove the XML has the right `resultType`. Integration tests executing the statement are required when mapping behavior must be guaranteed.

## 15. Practice Exercises

Using the lesson's `customer` table and `CustomerRow` class:

1. Write two methods `findById` and `findActive` sharing the same result type in XML while having different Mapper return types.
2. Add `findActiveIds` returning `List<Long>` and selecting only the ID column.
3. Add `findRawActive` returning `List<Map<String, Object>>`, and observe a single Map element representing one row.
4. Add `indexActive` using `@MapKey("id")`, confirming each entry's value is a `CustomerRow`.
5. Try a single-object query that yields multiple results to understand the multiplicity error.
6. If using a one-to-many relationship, draw both the outer collection and inner collection layers before writing `resultMap`.

You finish the lesson when you can answer two questions separately: "What type is a single result?" and "Through what shape does the caller receive those results?".

## 16. Key Takeaways

- `resultType` describes the mapped result type, not the Mapper method's outer collection.
- `List<CustomerRow>` usually pairs with `resultType="...CustomerRow"`.
- `resultMap.type` is also the result object type; the outer collection still lives in the Mapper signature.
- Single-row Map, list of Maps, and `@MapKey`-indexed Map are different contracts.
- Returning a single object type does not automatically limit SQL to one row.
- Collections inside an object graph are declared via relationship mapping, separate from the outer collection.
- Tests must verify both the result shape and the values of each important object.