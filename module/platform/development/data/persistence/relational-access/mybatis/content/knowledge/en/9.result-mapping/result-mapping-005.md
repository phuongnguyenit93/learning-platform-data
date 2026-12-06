# Determining the Element Type When a Method Returns a Collection

In MYBATIS, developers explicitly write SQL and declare how results map back to Java. When a query returns multiple rows, a Mapper method typically returns `List<T>`, `Set<T>`, or another collection type. It is essential to distinguish **the type of the collection holding the results** from **the type of each element MyBatis must construct from SQL data**.

This lesson belongs to the **Result Mapping** chapter and focuses on specifying element types in Mapper signatures, `resultType`, `resultMap`, and annotations. Mastering this contract keeps Mappers, `SqlSession`, dynamic queries, and Spring Boot integration consistent while preventing errors that only surface when callers pull elements out of a list.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish `List<ProductSummary>` from `ProductSummary` in mapping configuration.
- Choose `resultType` as the element type, not the outer collection type.
- Use `resultMap` to declare one object type and return multiple objects via the Mapper.
- Recognize the differences among lists of DTOs, lists of scalars, and lists of Maps.
- Distinguish a method's result collection from a collection property inside an object.
- Verify element types and field data rather than only checking that a list is non-empty.

## 2. Two Type Layers in a Multi-Row Result

Consider the method:

```java
List<ProductSummary> findByStatus(String status);
```

There are two layers:

```text
List<ProductSummary>
|    |
|    +-- Type of each element: ProductSummary
+------- Outer container type: List
```

Basic processing flow:

```text
Rows in ResultSet
        |
        v
Map each row / result per configuration
        |
        v
ProductSummary, ProductSummary, ProductSummary
        |
        v
Result collection returned for Mapper method
        |
        v
List<ProductSummary>
```

With the flat queries in this lesson, each row corresponds to one object. With nested relationship mapping, multiple SQL rows can be merged into one object graph; in that case, the outer element count cannot be deduced solely from the SQL row count. In either scenario, the mapped object type must still be clearly specified.

In XML, the standard declaration is:

```xml
resultType="com.example.product.ProductSummary"
```

not:

```xml
resultType="java.util.List"
```

`resultType` answers "what type is a mapped result object?", not "what container type does the method use?".

## 3. Complete Example with `List<DTO>`

### 3.1. Illustrative schema

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

A list screen only needs id, SKU, name, and price. It does not necessarily have to return the entire domain model with many other properties.

### 3.2. Element DTO

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;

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
}
```

### 3.3. Mapper interface

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductSummary> findByStatus(@Param("status") String status);
}
```

The generic `ProductSummary` informs callers of each element's type. `@Param("status")` explicitly names the SQL parameter.

### 3.4. Mapper XML using `resultType`

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <select id="findByStatus"
            resultType="com.example.product.ProductSummary">
        SELECT
            id,
            sku,
            product_name AS name,
            price
        FROM product
        WHERE status = #{status}
        ORDER BY id
    </select>

</mapper>
```

`ProductSummary` is the type of one element. The labels `id`, `sku`, `name`, and `price` align with Java properties for auto-mapping under typical configuration using column labels.

MyBatis recognizes this as a multi-result method via the Mapper return type. There is no need to declare an extra `ListProductSummary` class just to hold query rows.

### 3.5. Using the result

```java
List<ProductSummary> products = mapper.findByStatus("ACTIVE");

for (ProductSummary product : products) {
    System.out.println(product.getSku() + ": " + product.getName());
}
```

With standard collection queries that find no matching rows, the result is an empty collection. The loop handles that case cleanly without using `null` to signal "no elements".

## 4. `resultMap` Also Describes the Element Type

If you want to declare column-to-property relationships explicitly, replace the `select` with a `resultMap`:

```xml
<resultMap id="productSummaryMap"
           type="com.example.product.ProductSummary"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="sku" column="sku" />
    <result property="name" column="product_name" />
    <result property="price" column="price" />
</resultMap>

<select id="findByStatus" resultMap="productSummaryMap">
    SELECT
        id,
        sku,
        product_name,
        price
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

This is an alternative to the statement with the same `id` in the previous example; do not define both.

The type layers remain unchanged:

```text
resultMap.type = ProductSummary
Mapper returns = List<ProductSummary>
```

Do not declare:

```xml
<resultMap id="wrongMap" type="java.util.List">
    <!-- Properties id, sku, name do not describe a List -->
</resultMap>
```

The `type` of `resultMap` is the object described by the `property` declarations. Here, that is a product summary, not a list of products.

One `resultMap` can be referenced by multiple queries if they return the same data shape. Each method can choose a single object or multiple objects as its return type, provided the row multiplicity contract matches how it is called.

## 5. Common Element Types

| Java result | Element type to map | Typical configuration |
| --- | --- | --- |
| `List<ProductSummary>` | `ProductSummary` | DTO `resultType` or `resultMap` with DTO `type` |
| `List<Long>` | `Long` | `resultType="java.lang.Long"` |
| `List<String>` | `String` | `resultType="java.lang.String"` |
| `List<Map<String, Object>>` | One Map representing one row | `resultType="java.util.Map"` |
| `Set<ProductSummary>` | `ProductSummary` | Still maps DTO; must consider set semantics |

### 5.1. List of scalar values

Mapper:

```java
List<Long> findIdsByStatus(@Param("status") String status);
```

XML:

```xml
<select id="findIdsByStatus" resultType="java.lang.Long">
    SELECT id
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

Each element is a `Long` value, not a `ProductSummary` with only its `id` field populated.

With `List<String>`, also select one clearly intended column:

```xml
<select id="findNamesByStatus" resultType="java.lang.String">
    SELECT product_name
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

A matching `List<String> findNamesByStatus(...)` method is required when using this statement.

Do not select multiple columns and expect `resultType="java.lang.String"` to concatenate them into one string or create a DTO. When an element needs multiple properties, define an appropriate element type.

### 5.2. List of Maps, one Map per row

Mapper:

```java
List<java.util.Map<String, Object>> findRowsByStatus(
    @Param("status") String status
);
```

XML:

```xml
<select id="findRowsByStatus" resultType="java.util.Map">
    SELECT
        id AS product_id,
        sku AS product_sku,
        product_name AS product_name,
        price AS product_price
    FROM product
    WHERE status = #{status}
    ORDER BY id
</select>
```

The outer type is `List`. Each element is a `Map` holding one row's data. Map keys depend on column labels and how metadata is handled; value types depend on the data and driver—not every value is a `String`.

Maps can be helpful for flexible shapes, but callers must access fields via string keys and handle value types explicitly. DTOs provide better compile-time checking of property names and data usage.

A cast like:

```java
Long id = (Long) row.get("product_id");
```

must rely on a contract verified with the driver, not just the column name. When business logic needs stable data types, a DTO with proper mapping is usually clearer.

### 5.3. `Set` does not automatically fix join bugs

For:

```java
Set<ProductSummary> findDistinctProducts();
```

the element type is still `ProductSummary`. However, element uniqueness inside a `Set` depends on the object's `equals` and `hashCode` as well as the instantiated collection type.

The example JavaBean does not override `equals`/`hashCode`; two separate instances with the same `id` are not automatically considered the same product by domain semantics.

Do not swap `List` for `Set` to hide a join query returning duplicate rows. Determine the data you want, write proper SQL or relationship mapping, and then pick an appropriate collection. If ordering matters, do not assume an arbitrary `Set` preserves SQL order.

## 6. Key-Indexed Result Map Differs from `List<Map>`

The following two signatures do not mean the same thing:

```java
List<Map<String, Object>> findRows();
```

```java
Map<Long, ProductSummary> findProductsById();
```

The first signature returns multiple Maps, each representing a row. The second expects one outer Map with `id` as key and a product object as value.

For the second need, MyBatis supports `@MapKey`:

```java
import java.util.Map;
import org.apache.ibatis.annotations.MapKey;

@MapKey("id")
Map<Long, ProductSummary> findProductsById();
```

XML still maps elements to the DTO:

```xml
<select id="findProductsById" resultMap="productSummaryMap">
    SELECT
        id,
        sku,
        product_name,
        price
    FROM product
</select>
```

Here:

- `productSummaryMap` constructs each `ProductSummary`.
- `@MapKey("id")` specifies the property used as the key of the outer Map.
- The Map's value type is `ProductSummary`.

Do not change `resultType` to `java.util.Map` just because the outer type is `Map`. That would describe a different element shape.

The outer Map key must fit the data. If multiple results share the same key value, a plain Map cannot hold all results independently under that key; design clearly before using this structure.

## 7. Annotations and Inferring the Element Type

With annotated Mappers and concrete generic signatures, MyBatis can determine the element type for result mapping:

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        SELECT
            id,
            sku,
            product_name AS name,
            price
        FROM product
        WHERE status = #{status}
        ORDER BY id
        """)
    List<ProductSummary> findByStatus(@Param("status") String status);
}
```

Text blocks require a supporting Java version. For older versions, convert the SQL to standard string literals.

This is an alternative to an XML statement for the same method. To reuse an already-defined `resultMap`, you can reference it with `@ResultMap` according to project configuration conventions.

Concrete generics such as `List<ProductSummary>` help express the element type. Raw types or unresolved generics make the contract unclear:

```java
List findByStatus(String status);
```

```java
List<Object> findByStatus(String status);
```

Do not use `Object` just to avoid choosing a data model. If a query returns a stable shape, publish the exact element type.

With generic inherited Mappers or complex abstract hierarchies, verify that types resolve properly for the version and configuration in use. Explicitly specifying `resultMap`/`resultType` in XML is one way to keep the contract readable when needed.

## 8. Why Java Generics Do Not Fix Broken Mapping Config

Suppose the interface declares:

```java
List<ProductSummary> findByStatus(@Param("status") String status);
```

while the XML uses:

```xml
<select id="findByStatus" resultType="java.util.Map">
    SELECT id, sku, product_name, price
    FROM product
    WHERE status = #{status}
</select>
```

The configuration asks to build a `Map` for each row, whereas the signature declares `ProductSummary`. The two sides conflict.

Because Java generics undergo type erasure at runtime, a `List` instance can cross the call boundary before individual elements are cast to what the caller expects. Errors may surface while iterating the list:

```java
for (ProductSummary product : mapper.findByStatus("ACTIVE")) {
    System.out.println(product.getName());
}
```

Do not try to solve this with stronger casts or suppressing compiler warnings. Make the element type produced by MyBatis match the type declared by the Mapper.

Similarly, declaring `resultType="java.util.List"` does not instruct MyBatis to "return multiple DTOs." It puts the wrong object class in the element role and can cause errors during instantiation or mapping.

## 9. Result Collections vs. Collection Properties Inside an Object

Distinguish two problems:

```java
List<DepartmentView> findDepartments();
```

and:

```java
class DepartmentView {
    private Long id;
    private String name;
    private List<EmployeeView> employees;
    // Corresponding getters/setters
}
```

There are two collection layers with different meanings:

```text
List<DepartmentView>                  ← method's result collection
    DepartmentView
        employees: List<EmployeeView> ← inner property collection
```

A relationship `resultMap` can describe both object types:

```xml
<resultMap id="departmentMap"
           type="com.example.department.DepartmentView"
           autoMapping="false">
    <id property="id" column="department_id" />
    <result property="name" column="department_name" />

    <collection property="employees"
                ofType="com.example.department.EmployeeView"
                notNullColumn="employee_id">
        <id property="id" column="employee_id" />
        <result property="name" column="employee_name" />
    </collection>
</resultMap>
```

This example illustrates the mapping shape, assuming the Java classes exist and a join query returns the declared column labels.

Reading each attribute:

| Configuration | Type being described |
| --- | --- |
| `resultMap type="DepartmentView"` | Outermost mapped object |
| Mapper `List<DepartmentView>` | Collection of outermost objects returned to caller |
| `collection property="employees"` | Property holding multiple elements inside each department |
| `ofType="EmployeeView"` | Type of each element inside that property |

Do not use `ofType` on `<select>` to declare the element type of `List<DepartmentView>`. That attribute is for `<collection>` configuration in relationship mappings.

Nor should `resultMap.type` be set to `List<DepartmentView>`; XML expects the class name or type alias of the mapped object, not Java generic syntax.

## 10. Choosing Types by Result Shape and Multiplicity

### 10.1. One row differs from multiple rows

```java
ProductSummary findById(Long id);
```

declares one product. Under normal Mapper invocation, the corresponding query should not return arbitrarily many products; multiple results for a single-object method violate expectations.

```java
List<ProductSummary> findByStatus(String status);
```

declares multiple products. No results yields an empty list, not an object with all `null` fields.

Having the same `resultType` name does not decide the outer multiplicity. It defines the element type; the Mapper signature and invocation mechanism determine whether one or multiple results are received.

### 10.2. Do not use `List<List<T>>` as a substitute for a data model

If a screen needs products grouped by category, merely changing the signature to `List<List<ProductSummary>>` does not teach MyBatis how to group. You need a grouping object with a clear identifier or an explicit processing step matching business logic.

A type such as:

```java
class CategoryProducts {
    private Long categoryId;
    private List<ProductSummary> products;
    // Corresponding getters/setters
}
```

expresses the structure much more clearly if that is the required result shape. Queries and relationship mappings must be designed accordingly.

### 10.3. Pagination wrappers are not elements

Wrappers such as `Page<ProductSummary>` or `SearchResult<ProductSummary>` can hold total row counts, page numbers, and data lists. Core MyBatis does not automatically build arbitrary business wrappers from that signature alone.

Typically a service layer or configured mechanism/plugin is needed to combine data and metadata. Regardless of the solution, each data row's type is still `ProductSummary`, not the entire wrapper.

## 11. When Calling `SqlSession` Directly

Statements can be invoked without an interface:

```java
List<ProductSummary> products = session.selectList(
    "com.example.product.ProductMapper.findByStatus",
    "ACTIVE"
);
```

This snippet illustrates a direct call passing a single string value as parameter. For statements designed with named parameters, a `Map` can be passed to express those names clearly:

```java
java.util.Map<String, Object> parameters =
    java.util.Map.of("status", "ACTIVE");

List<ProductSummary> products = session.selectList(
    "com.example.product.ProductMapper.findByStatus",
    parameters
);
```

The generic type on the receiving variable does not alter the statement's `resultType` or `resultMap` configuration. If the statement creates a `Map` per row, declaring the variable as `List<ProductSummary>` does not automatically convert them into DTOs.

A Mapper interface with concrete generics places the contract close to the point of use. When invoking by string statement ID, authors must take extra care to keep statement names, parameters, and element types consistent.

## 12. Verifying Element Types and Data

This is a testing guide for learning applications. An integration test should prepare data, call the real Mapper, and inspect elements created from JDBC results.

A basic case:

```java
List<ProductSummary> products = mapper.findByStatus("ACTIVE");

assertEquals(2, products.size());

ProductSummary first = products.get(0);
assertEquals(Long.valueOf(10L), first.getId());
assertEquals("KB-001", first.getSku());
assertEquals("Bàn phím", first.getName());
assertNotNull(first.getPrice());
assertEquals(
    0,
    new java.math.BigDecimal("450000.00").compareTo(first.getPrice())
);
```

The example assumes data is loaded and `ORDER BY id` makes order deterministic. Assertions belong to the test framework in use.

When diagnosing a type-mismatched configuration, you can inspect elements without casting to the DTO:

```java
List<?> products = mapper.findByStatus("ACTIVE");

assertFalse(products.isEmpty());
assertInstanceOf(ProductSummary.class, products.get(0));
```

Type checking is a diagnostic step; checking field data is still necessary. An object of the right class whose `name` is unmapped fails the query contract.

Cases to cover based on usage scope:

- No matching rows: empty collection.
- One row: one element with full expected data.
- Multiple rows: exact element count and order if the query guarantees ordering.
- Column labels differing from properties: verify aliases or `resultMap` connect properly.
- Nullable values: choose Java types and expectations accordingly.
- For `Set` or outer `Map`: check uniqueness and duplicate key/element behavior per chosen contract.

Do not only assert the list is non-null. That verifies neither element type, count, nor mapping quality.

## 13. Practice Exercises

### Exercise 1: Fix configuration type

Given the Mapper:

```java
List<ProductSummary> findAll();
```

and XML:

```xml
<select id="findAll" resultType="java.util.ArrayList">
    SELECT id, sku, product_name, price
    FROM product
</select>
```

Tasks:

1. Identify which type layer was misdeclared.
2. Rewrite using the proper `resultType` and suitable aliases.
3. Write an alternative version using `resultMap`.

### Exercise 2: Change element shapes

On the same `product` table, write three separate methods and statements:

1. `List<Long>` returning only IDs.
2. `List<ProductSummary>` returning product list data.
3. `List<Map<String, Object>>` returning each row as a Map.

Explain why the `resultType` of the three queries differs even though all return multiple rows.

### Exercise 3: Distinguish outer Map and element Map

Compare:

```java
List<Map<String, Object>> findRows();
```

and:

```java
@MapKey("id")
Map<Long, ProductSummary> findByIdAsMap();
```

Specify the outermost collection/map, the type of a single mapped result, and how the caller retrieves one product in each option.

### Exercise 4: Nested collections

A method returns `List<DepartmentView>`, and each `DepartmentView` has `List<EmployeeView> employees`. Identify:

1. `type` of the outermost `resultMap`.
2. `property` of `<collection>`.
3. `ofType` of the inner elements.
4. Why `java.util.List` is not used as `type` of the outermost `resultMap`.

## 14. Key Takeaways

When a method returns `List<T>` or a similar collection, clearly identify **what `T` is**. In standard result mapping, `resultType` or `resultMap.type` describes the element object; the outer collection belongs to how the method receives the result collection.

Keep Mapper signatures, SQL, column labels, and mapping configuration consistent. Java generics publish the contract, while testing through the Mapper verifies whether actual elements match that contract in both type and data.