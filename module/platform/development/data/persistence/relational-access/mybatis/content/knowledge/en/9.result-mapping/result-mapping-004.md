# Mapping Scalars, JavaBeans, and Maps

A query may return just a count, a selling price, a product object, or a set of columns without a fixed Java class. Choosing the right result shape helps the mapper clearly express the data the caller will receive while avoiding casts and assumptions about row multiplicity.

In the **Result Mapping** chapter of MYBATIS, the three common shapes are **scalar values**, **JavaBeans**, and **Maps**. MyBatis maps JDBC data into these shapes while the application retains full control over writing SQL. The mapper's return type and mapping configuration must together describe a single data contract.

This lesson uses product query examples with PostgreSQL-compatible SQL. The main examples do not require nested relationship mapping or custom `TypeHandler`s; the focus is on choosing the right result shape and understanding how MyBatis populates values.

## 1. First, Separate Row Shape from Row Multiplicity

Two questions to answer before declaring a mapper:

1. Should a single result row be represented as a scalar, a bean, or a map?
2. Can the query return zero rows, one row, or multiple rows?

Examples:

| Data per row | Expected row count | Appropriate return type |
|---|---|---|
| A count | One row | `Long` |
| A product name | Zero or one row | `String` |
| A selling price | Zero or one row | `BigDecimal` |
| An ID | Multiple rows | `List<Long>` |
| Multiple stable product columns | Zero or one row | `ProductSummary` |
| Multiple stable product columns | Multiple rows | `List<ProductSummary>` |
| Columns of a flexible single row | Zero or one row | `Map<String, Object>` |
| Columns of multiple flexible rows | Multiple rows | `List<Map<String, Object>>` |
| Multiple products accessed by ID | Multiple rows | `Map<Long, ProductSummary>` with appropriate `@MapKey` |

A `Map<String, Object>` of **one row** and a `Map<Long, ProductSummary>` used to **index multiple rows** are two different structures. Do not assume that every method returning `Map` automatically aggregates multiple SQL rows.

## 2. Practice Data

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    unit_price DECIMAL(15, 2),
    is_active BOOLEAN
);

INSERT INTO product (
    product_id, product_name, unit_price, is_active
)
VALUES (101, 'Sổ tay', 45000.00, TRUE);

INSERT INTO product (
    product_id, product_name, unit_price, is_active
)
VALUES (102, 'Bút máy', NULL, NULL);
```

The data intentionally includes a product without a price and without an active flag. This helps observe the difference between a record with `NULL` columns and a non-existent record.

When reading into a bean or map in the examples below, queries use these column labels:

```text
id, name, price, active
```

These aliases clarify the result contract independently of physical names like `product_id` or `unit_price`. Standard MyBatis configuration uses column labels provided by JDBC via `useColumnLabel=true`.

## 3. Mapping a Single Scalar Value

### 3.1. A count

Interface:

```java
Long countProducts();
```

XML:

```xml
<select id="countProducts" resultType="java.lang.Long">
    SELECT COUNT(*) FROM product
</select>
```

The query returns one row containing one value. There is no need for a `CountResult` class with a single count property if the caller only needs that number.

With `COUNT(*)` and no `GROUP BY`, an empty table still yields one row with value `0`. Do not generalize this behavior to all aggregate functions: `SUM(...)` over a set with no values to add can return `NULL`.

`Long` fits better than `Integer` when counts may grow large. Type selection should consider the data domain, not just the small dataset in an example.

### 3.2. A string or decimal number

```java
String findNameById(
    @org.apache.ibatis.annotations.Param("id") Long id
);

java.math.BigDecimal findPriceById(
    @org.apache.ibatis.annotations.Param("id") Long id
);
```

```xml
<select id="findNameById" resultType="java.lang.String">
    SELECT product_name
    FROM product
    WHERE product_id = #{id}
</select>

<select id="findPriceById" resultType="java.math.BigDecimal">
    SELECT unit_price
    FROM product
    WHERE product_id = #{id}
</select>
```

There are no bean property names to match in these two queries. MyBatis uses the declared scalar type to read the column value through its type-handling mechanism.

Select only the required column. If a query selects multiple columns while `resultType` is a single scalar, there is no Java structure to store all those columns. Do not rely on reading one column by position to mask an unclear result contract.

### 3.3. One column, multiple rows

```java
java.util.List<Long> findAllIds();
```

```xml
<select id="findAllIds" resultType="java.lang.Long">
    SELECT product_id
    FROM product
    ORDER BY product_id
</select>
```

`resultType` is still `Long`, because that is the type of **each element**. `List` is expressed in the method signature, not as the type of a row.

### 3.4. Scalar limitations when `NULL` is possible

Calling `findPriceById(102L)` can return `null` because the product exists but `unit_price` is `NULL`. Calling with a non-existent ID also returns `null` because there are no rows.

If business logic must distinguish the two situations, returning a single price value is not enough. You can return a DTO containing both ID and price, or use another query/contract that explicitly expresses existence.

Avoid primitive types for a method that might yield no result. For instance, a mapper returning `long` cannot represent `null`; MyBatis may raise an error when the method has to return `null`. `Long` can represent that state, though the service layer must still handle its meaning.

## 4. Mapping a JavaBean for a Stable Structure

A JavaBean provides explicit property names and data types for each field.

```java
package example.products;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String name;
    private BigDecimal price;
    private Boolean active;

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

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

The class has a default no-arg constructor, properties with getters/setters, and types capable of representing nullable data. `BigDecimal` represents decimal prices; `Boolean` distinguishes `true`, `false`, and `null`.

### 4.1. `resultType` and aliases matching properties

```java
ProductSummary findSummaryById(
    @org.apache.ibatis.annotations.Param("id") Long id
);
```

```xml
<select id="findSummaryById"
        resultType="example.products.ProductSummary">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    WHERE product_id = #{id}
</select>
```

The labels `id`, `name`, `price`, and `active` match the bean properties. MyBatis can automatically populate values by name under typical auto-mapping configuration.

You do not need to enable `mapUnderscoreToCamelCase` for this approach because the query already supplies directly matching aliases. Enabling that rule would also not automatically turn `unit_price` into `price`: by formal convention, it corresponds to `unitPrice`, which is a different name.

### 4.2. `resultMap` when name relationships need explicit declaration

An alternative for the statement above is declaring:

```xml
<resultMap id="productSummaryMap"
           type="example.products.ProductSummary"
           autoMapping="false">
    <id property="id" column="product_id"/>
    <result property="name" column="product_name"/>
    <result property="price" column="unit_price"/>
    <result property="active" column="is_active"/>
</resultMap>
```

And replacing the statement configuration with:

```xml
<select id="findSummaryById" resultMap="productSummaryMap">
    SELECT product_id, product_name, unit_price, is_active
    FROM product
    WHERE product_id = #{id}
</select>
```

The two `findSummaryById` snippets are alternatives; do not declare duplicate IDs in the same mapper. Do not specify both `resultType` and `resultMap` simultaneously expecting them to supplement each other.

`<id>` represents the identifier property in the mapping. It does not generate keys or create database constraints.

### 4.3. List of beans

```java
java.util.List<ProductSummary> findAllSummaries();
```

```xml
<select id="findAllSummaries"
        resultType="example.products.ProductSummary">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    ORDER BY product_id
</select>
```

Each row produces one `ProductSummary`. When there are no rows, the mapper returns an empty list. A bean with `price == null` is still a valid element if the record exists and other fields such as ID were returned.

## 5. `Map` of a Single Row: Column Names Are Keys, JDBC Values Are Data

When result structure is flexible or you do not want a dedicated DTO, a row can be mapped to a map:

```java
java.util.Map<String, Object> findRowAsMap(
    @org.apache.ibatis.annotations.Param("id") Long id
);
```

```xml
<select id="findRowAsMap" resultType="map">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    WHERE product_id = #{id}
</select>
```

For product `101`, the expected shape is:

```text
{
    "id":     101,
    "name":   "Sổ tay",
    "price":  45000.00,
    "active": true
}
```

This is a map containing the columns of **one record**. The key `"id"` is the column label, not the numeric value `101`.

### 5.1. Aliases form the key naming contract

If SQL changes `product_name AS name` to `product_name AS title`, code reading `row.get("name")` is not automatically updated.

Under typical configuration, JDBC column names or labels determine the keys. Letter casing can also be influenced by SQL and driver rules. The example uses simple lowercase aliases so result names remain clear.

`mapUnderscoreToCamelCase` is not a tool that automatically renames all `Map` keys. Do not use a setting intended for bean property lookup to assume a `unit_price` label will reliably become a `unitPrice` key.

### 5.2. `Object` does not carry a type contract like a bean property

When reading:

```java
java.util.Map<String, Object> row = mapper.findRowAsMap(101L);
Object rawPrice = row.get("price");
```

The caller must understand the actual data type. For `DECIMAL`, the value is typically read as `BigDecimal` in a suitable environment, yet `Object` gives the compiler no guarantee at the usage site.

Do not cast every numeric column to `Long` or every temporal column to `String` just because they sit in a map. Changing a SQL expression, switching drivers, or altering a column type can change the actual value type.

A `Map` fits when flexibility is an intentional requirement. Once a structure stabilizes and is shared across layers, a typed bean or DTO makes reading data and evolving the contract easier to control.

### 5.3. `NULL` can prevent a key from appearing

Under typical configuration, `callSettersOnNulls` is off. For map results, a column with a `NULL` value may not be added as an entry with a `null` value.

Therefore, with product `102`, do not assume the map always contains all four keys. `row.get("price") == null` may mean the SQL value was `NULL`, or that no corresponding entry was inserted.

If the contract requires retaining entries for `NULL` columns, consider configuring:

```xml
<settings>
    <setting name="callSettersOnNulls" value="true"/>
</settings>
```

This is a broad setting that also affects calling setters on beans. Choose it based on the application's data contract, not just to mask an alias error.

For a row where every selected column is `NULL`, there are also rules governing whether an empty result object is created. The map examples here always select a non-NULL `product_id` to avoid conflating that case with a normal record that happens to have some `NULL` columns.

## 6. Multiple Rows as Maps Need an Outer `List`

Interface:

```java
java.util.List<java.util.Map<String, Object>> findAllRowsAsMaps();
```

XML:

```xml
<select id="findAllRowsAsMaps" resultType="map">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    ORDER BY product_id
</select>
```

Result shape:

```text
[
    {"id": 101, "name": "Sổ tay", ...},
    {"id": 102, "name": "Bút máy", ...}
]
```

`resultType="map"` describes each row. `List<...>` in the interface describes the collection of rows.

If you keep a method returning a plain `Map<String, Object>` while removing the `WHERE` clause so SQL returns multiple rows, MyBatis does not automatically turn rows into entries. The method expects a single result and may raise an error because more than one row was returned.

Nor should you rely on the iteration order of a plain map's entries to dictate column display order on a screen. If a UI needs column order, provide an explicit ordering model; a map does not replace report metadata.

## 7. A Map Indexing Multiple Beans Using `@MapKey`

Sometimes the caller needs to look up products by ID without scanning a list. The desired shape is:

```text
{
    101: ProductSummary(...),
    102: ProductSummary(...)
}
```

The outer keys are ID values, while each value is an entire bean. You can declare:

```java
@org.apache.ibatis.annotations.MapKey("id")
java.util.Map<Long, ProductSummary> findAllSummariesById();
```

XML still maps **each row into a `ProductSummary`**:

```xml
<select id="findAllSummariesById"
        resultType="example.products.ProductSummary">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    ORDER BY product_id
</select>
```

MyBatis constructs the result objects and then uses each object's `id` property as the map key. The value of `@MapKey` is the property name on the mapped result, not necessarily the physical column name in the table.

### 7.1. Generics do not automatically enable indexing

Writing `Map<Long, ProductSummary>` alone does not tell MyBatis which property to use as the key. `@MapKey("id")` provides that information.

Do not change `resultType` to `map` just because the method's outermost return type is `Map`. In this approach, each row's type is still `ProductSummary`.

### 7.2. Keys must be suitable and sufficiently unique

If multiple rows share the same key value, they do not automatically become a list inside the map. One value can overwrite another under the same key.

For example, using the `active` flag as a key does not produce:

```text
true → list of all active products
```

That is a grouping problem. If you need multiple objects per key, design a structure such as `Map<K, List<V>>` with an explicit grouping step rather than expecting `@MapKey` to infer it.

The key type must also match. If the `id` property is `Long`, declaring `Map<Long, ProductSummary>` expresses the intent accurately. Generics do not fix a property mapped with the wrong type.

## 8. Complete Interface for the Main Examples

The following interface gathers the options for practice; each method needs a statement with the matching ID in the XML mapper:

```java
package example.products;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Long countProducts();

    String findNameById(@Param("id") Long id);

    BigDecimal findPriceById(@Param("id") Long id);

    List<Long> findAllIds();

    ProductSummary findSummaryById(@Param("id") Long id);

    List<ProductSummary> findAllSummaries();

    Map<String, Object> findRowAsMap(@Param("id") Long id);

    List<Map<String, Object>> findAllRowsAsMaps();

    @MapKey("id")
    Map<Long, ProductSummary> findAllSummariesById();
}
```

The XML snippets in this lesson belong inside the element:

```xml
<mapper namespace="example.products.ProductMapper">
    <!-- Declare resultMaps if used, then mapped statements. -->
</mapper>
```

When practicing `findSummaryById`, choose either the alias-with-`resultType` option or the raw-columns-with-`resultMap` option. Do not declare two statements with the same ID.

## 9. Calling the Mapper and Observing the Three Shapes

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured with the mapper registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Long count = mapper.countProducts();
    ProductSummary product = mapper.findSummaryById(101L);
    java.util.Map<String, Object> row = mapper.findRowAsMap(101L);
    java.util.Map<Long, ProductSummary> productsById =
        mapper.findAllSummariesById();

    System.out.println(count);
    System.out.println(product.getName());
    System.out.println(row.get("name"));
    System.out.println(productsById.get(101L).getName());
}
```

The sample data ensures product `101` exists. In production code, lookup-by-ID calls must handle the missing-record case before calling getters or accessing deeper fields.

Difference at the call site:

```text
Scalar:          price
JavaBean:        product.getPrice()
Single-row Map:  row.get("price")
Map by ID:       productsById.get(101L).getPrice()
```

These are distinct contracts. A clear method name and explicit return type help callers know which shape they are receiving.

## 10. Row Count and `NULL` Across Result Shapes

| Return shape | No rows | One row with data | Multiple rows |
|---|---|---|---|
| Reference scalar | `null` | Read value, possibly `null` if column is `NULL` | Error if method expects a single result |
| Single JavaBean | `null` | One mapped object | Error if method expects a single result |
| Single-row Map | `null` | One map with column data per config | Error if method expects a single result |
| `List<T>` | Empty list | One element | Multiple elements |
| Indexed Map with `@MapKey` | Empty map | One entry if key is valid | Multiple entries by key; overwrite risk on duplicate keys |

The table describes standard queries with at least one non-NULL identifying value for object rows. Queries returning an all-NULL row require additional awareness of empty-object creation settings.

Do not add `LIMIT 1` just to silence a too-many-results error if business logic truly expects uniqueness. Determine why SQL returned multiple rows, whether conditions or constraints are missing, and if picking one row, what the selection criteria should be.

## 11. Choosing Result Shapes by Purpose

| Need | Usually appropriate choice | What to keep clear |
|---|---|---|
| A check, count, or single column | Scalar | Data type, `NULL`, and row count |
| Screen or API with stable fields | JavaBean or typed DTO | Column names, properties, types, and contract evolution |
| Report with flexible columns | Map or list of maps | Column labels, actual value types, `NULL`, and metadata |
| Accessing multiple objects by key | Map with `@MapKey` | Key property must be accurate and unintentionally non-unique |

Do not return an entire bean if the caller only needs a count. Nor should you switch every query to a map just to avoid declaring Java classes: casts and string key lookups push ambiguity to many other parts of the application.

If exposing a map in a public API response, control the selected columns. Switching from an explicit column list to `SELECT *` can accidentally alter the response shape or leak unnecessary fields into the output.

## 12. Common Mistakes

| Practice or symptom | Cause | How to fix |
|---|---|---|
| `resultType="java.util.List"` for a list of beans | Confusing collection type with each row's type | Use element type in XML, `List<T>` in interface |
| Single Map receiving multi-row query | Confusing single-row map with indexed map | Use `List<Map<...>>` or `@MapKey` as needed |
| Map by ID loses some rows | Multiple rows share the same key property | Choose a unique key or use a grouping structure |
| `price` in bean is `null` despite table having price | Column lacks matching alias/mapping | Match `unit_price` with `price` property |
| `row.get("price")` returns `null` | Column is `NULL`, key not added, or alias mismatch | Inspect SQL, column labels, and `NULL` settings |
| Primitive fails to receive result | Query returns zero rows or `NULL` | Use a reference type and handle `NULL` meaning |
| Casting a map value fails | Wrong assumption about JDBC type | Choose a typed DTO or explicitly verify/convert values |
| Using `@MapKey("product_id")` when bean only has `id` | Confusing column name with result property | Use the mapped property name, here `id` |

A mapper not throwing an exception is not enough to conclude the result is right. Bugs like missing bean properties or overwritten map keys can produce valid-looking objects that are missing data. Verify the specific fields, element counts, and keys required by business logic.

## 13. Practice Exercises

Using the sample data, perform in order:

1. Read the price of product `101`, product `102`, and a non-existent ID. Explain the two different causes that can yield `null` from the scalar method.
2. Read product `102` as a bean and verify that ID still has a value even though `price` and `active` are `NULL`.
3. Read the same product as a map and observe the actual key set under your active `callSettersOnNulls` setting.
4. Read all data using `List<ProductSummary>` and `List<Map<String, Object>>`; compare their shapes at the usage site.
5. Fetch `Map<Long, ProductSummary>` with `@MapKey("id")` and look up product `101` using key `101L`.
6. Analyze the consequences of choosing a non-unique property for `@MapKey`, or removing the annotation while keeping the indexed map return type.

Before finalizing a read mapper, be able to state the type of each row, valid row multiplicity, name and type of each needed value, and how `NULL` is represented. These decisions keep SQL, Mappers, and Java objects aligned under one contract as the application grows.