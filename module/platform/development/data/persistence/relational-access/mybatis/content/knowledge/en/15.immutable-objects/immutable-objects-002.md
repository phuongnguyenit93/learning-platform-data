# Declaring constructor, idArg, and arg in resultMap

## 1. Goals and Use Case

A catalog screen needs to read products consisting of an identifier, SKU, unit price, and stock quantity. The Java object serving the screen only needs to be created from query data and passed up to the service layer; the application does not need to mutate individual properties afterward. We can represent this result with a class that has `final` fields, a constructor receiving all required data, and only getters.

In MyBatis, the `<constructor>` section of a `resultMap` describes how to pass data from a result row into a Java constructor. Inside it, `<idArg>` declares an identifying argument and `<arg>` declares the remaining arguments. Both pass values into the constructor when the object is created. This structure is described in the [MyBatis Result Maps documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#Result_Maps).

After this lesson, you will be able to:

- Write a `resultMap` with `constructor`, `idArg`, and `arg` for a simple immutable class.
- Correctly match SQL column labels, Java types, and argument positions.
- Distinguish the identifier of a `resultMap`, an identifying argument, and an input parameter of a Mapper.
- Recognize common configuration errors before extending to relationship mapping.

## 2. How the Three Components Work Together

Consider the following constructor:

```java
public ProductSnapshot(Long id, String sku,
                       BigDecimal unitPrice, Integer stock) {
    // Assign data and validate conditions.
}
```

The mapping contract must answer four questions: which class to instantiate, which constructor signature to invoke, which column to take each value from, and which Java type to convert each value to.

```xml
<resultMap id="productSnapshotMap"
           type="com.example.catalog.ProductSnapshot"
           autoMapping="false">
  <constructor>
    <idArg column="product_id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="unit_price" javaType="java.math.BigDecimal"/>
    <arg column="stock_quantity" javaType="java.lang.Integer"/>
  </constructor>
</resultMap>
```

In this self-contained example, the relationship between the elements is:

| Declaration | Meaning in the example |
| --- | --- |
| `resultMap.id="productSnapshotMap"` | Configuration name referenced by the `select` statement |
| `resultMap.type` | Class of each result element |
| `constructor` | Argument list used when creating the object |
| `idArg column="product_id"` | Value of `id` passed into the constructor, also marked as an identifier |
| `arg column="sku"` | Value of SKU passed into the constructor |
| `javaType="java.math.BigDecimal"` | Java type of the unit price argument |

`productSnapshotMap` is the name of a configuration; `product_id` is a column label in `ResultSet`; `id` is a Java parameter in the constructor. These three names belong to three different roles, so there is no requirement that they be identical.

When not using the `name` attribute, keep the declaration list in the constructor's order. With the configuration above, object creation can be pictured as follows:

```java
new ProductSnapshot(
    /* product_id */ 101L,
    /* sku */ "KB-01",
    /* unit_price */ new BigDecimal("450000.00"),
    /* stock_quantity */ 12
);
```

This is an illustrative view of the example to show where data goes; MyBatis performs the reading and object instantiation through the framework's mapping infrastructure.

## 3. Complete Example: Reading an Immutable Product Model

### 3.1. Result Class

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductSnapshot {
    private final Long id;
    private final String sku;
    private final BigDecimal unitPrice;
    private final Integer stock;

    public ProductSnapshot(Long id, String sku,
                           BigDecimal unitPrice, Integer stock) {
        this.id = Objects.requireNonNull(id, "id");
        this.sku = Objects.requireNonNull(sku, "sku");
        this.unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be non-negative");
        }
        if (stock != null && stock < 0) {
            throw new IllegalArgumentException("stock must be non-negative");
        }
        this.stock = stock;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public Integer getStock() {
        return stock;
    }
}
```

The value types used here are immutable. Therefore, the class does not need defensive copies for these fields. If they are replaced with a list or a data type whose contents can be modified, making the field `final` alone is not enough to protect the entire state.

The constructor enforces the example's own convention: `id`, `sku`, and `unitPrice` must have values; `stock` may be absent and, when present, must be non-negative. Placing these checks in the constructor ensures created objects always obey the model's convention. You must ensure query data satisfies the convention, even when reading legacy data or performing a `LEFT JOIN`.

### 3.2. Illustrative Table and Data

```sql
CREATE TABLE catalog_product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL,
    stock_quantity INTEGER
);

INSERT INTO catalog_product (
    product_id, sku, unit_price, stock_quantity
) VALUES (
    101, 'KB-01', 450000.00, 12
);
```

This is minimal data for tracing the mapping. When applying to a real database system, use the DDL and data types agreed upon in the project, especially regarding currency precision and key generation mechanisms.

### 3.3. Java Mapper

```java
package com.example.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductSnapshot findById(@Param("id") long id);
}
```

The `id` parameter of this method is used to look up the data row. It is independent of the `id` argument of `ProductSnapshot`: one value goes into SQL, and the other goes from the SQL result into the object.

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductMapper">

  <resultMap id="productSnapshotMap"
             type="com.example.catalog.ProductSnapshot"
             autoMapping="false">
    <constructor>
      <idArg column="product_id" javaType="java.lang.Long"/>
      <arg column="sku" javaType="java.lang.String"/>
      <arg column="unit_price" javaType="java.math.BigDecimal"/>
      <arg column="stock_quantity" javaType="java.lang.Integer"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="productSnapshotMap">
    SELECT product_id, sku, unit_price, stock_quantity
    FROM catalog_product
    WHERE product_id = #{id}
  </select>

</mapper>
```

Assuming the XML resource is registered in the MyBatis configuration, the following call reads a product:

```java
ProductSnapshot product = mapper.findById(101L);
if (product != null) {
    System.out.println(product.getSku());       // KB-01
    System.out.println(product.getUnitPrice()); // 450000.00
    System.out.println(product.getStock());     // 12
}
```

The `if` block handles the case where the query returns no row. That is a different situation from a row existing while one of its columns holds SQL `NULL`.

`autoMapping="false"` expresses the example's choice: all data needed to construct `ProductSnapshot` is declared directly inside `constructor`. When columns are added to SQL, readers can still look at the configuration to determine which values participate in object creation.

## 4. column and javaType Must Be Checked Against Two Different Ends

`column` is checked against the result column label; `javaType` is checked against the Java argument type. Read each XML line against these two ends rather than inferring from field names.

For example, SQL renames a column:

```sql
SELECT product_id AS product_key,
       sku,
       unit_price,
       stock_quantity
FROM catalog_product
WHERE product_id = #{id}
```

Then the first argument changes to:

```xml
<idArg column="product_key" javaType="java.lang.Long"/>
```

The constructor still receives `Long id`. There is no need to rename the parameter to `productKey` merely because the SQL label is `product_key`.

This lesson uses fully qualified class names to make the signature explicit. When using aliases, remember that MyBatis distinguishes aliases for wrappers and primitives: `int` represents `Integer`, whereas `_int` represents primitive `int`; similarly `long` and `_long`. The list of aliases is documented in the [MyBatis configuration documentation](https://mybatis.org/mybatis-3/configuration.html#typeAliases).

For the constructor `ProductSnapshot(Long, String, BigDecimal, Integer)`, the four declared types must match that exact signature. Do not replace `java.lang.Long` with `_long` just because the database column is `BIGINT`. The SQL type and the constructor parameter type belong to two different contract layers.

## 5. idArg Carries Additional Identification Meaning

In the product model, `product_id` is the appropriate choice for `idArg` because a single value identifies one product. This identification marker becomes particularly important later when mapping multiple joined rows into nested object structures. MyBatis has a mechanism for creating row keys from mappings; you can inspect `createRowKey` in the [DefaultResultSetHandler source](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.html).

When selecting identifying columns, start from the object that the `resultMap` describes. For instance, an inventory object at a warehouse might require both the warehouse ID and the product ID:

```java
public StockSnapshot(Long warehouseId, Long productId, Integer quantity) {
    // ...
}
```

```xml
<constructor>
  <idArg column="warehouse_id" javaType="java.lang.Long"/>
  <idArg column="product_id" javaType="java.lang.Long"/>
  <arg column="quantity" javaType="java.lang.Integer"/>
</constructor>
```

Here both identity components are passed into the constructor before `quantity`, matching the order of the illustrated signature. If only the product ID were used to identify inventory, data across two warehouses would lose part of the identifying information needed when assembling complex result structures.

Specifying `idArg` does not automatically create a `PRIMARY KEY` constraint in the database, does not generate new keys, does not generate `equals`/`hashCode` methods, and does not replace input validation in the constructor. Nor should it be treated as a guarantee that every query will automatically deduplicate rows. When SQL returns multiple rows for a method expecting a single result, re-check the query and the return contract.

## 6. name Enables Describing Arguments by Name

For constructors with many arguments, you can declare names to reduce dependence on XML order. This approach requires parameter names that MyBatis can recognize: for example, placing `@Param` directly on constructor parameters. Another option is preserving names during compilation with `-parameters` and enabling `useActualParamName`. This mechanism is described in the [constructor section of the Mapper XML documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Example of a constructor with explicit names:

```java
public ProductSnapshot(
        @org.apache.ibatis.annotations.Param("id") Long id,
        @org.apache.ibatis.annotations.Param("sku") String sku,
        @org.apache.ibatis.annotations.Param("unitPrice") BigDecimal unitPrice,
        @org.apache.ibatis.annotations.Param("stock") Integer stock) {
    // Keep assignments and validations as in the main example.
}
```

The corresponding XML can reorder the following `arg` elements:

```xml
<constructor>
  <idArg name="id" column="product_id" javaType="java.lang.Long"/>
  <arg name="stock" column="stock_quantity" javaType="java.lang.Integer"/>
  <arg name="sku" column="sku" javaType="java.lang.String"/>
  <arg name="unitPrice" column="unit_price" javaType="java.math.BigDecimal"/>
</constructor>
```

`name="stock"` refers to the constructor parameter; `column="stock_quantity"` refers to the SQL data source. Putting `@Param("id")` on the `ProductMapper.findById` method does not supply names for the result class's constructor. If you choose an explicit-name strategy, apply it on the constructor itself and declare it consistently for all arguments.

## 7. NULL and Rules of the Java Model

The example uses `Integer stock` to represent the possibility of an unknown stock quantity. When a row has `stock_quantity = NULL`, the application should preserve and handle the chosen meaning of absence instead of implicitly treating it as zero.

```java
Integer stock = product.getStock();
String stockLabel = stock == null ? "Unspecified" : stock.toString();
```

If the model requires stock quantity to always be known, align that rule across the data, SQL, and constructor. For example, set the column `NOT NULL` after cleaning legacy data; or have the query produce a substitute value if that is genuinely the domain rule. Putting `COALESCE(stock_quantity, 0)` into SQL just to avoid an error can alter the meaning of the data.

Similarly, the example's constructor rejects `unitPrice = null` and negative prices. When instantiation fails, examine both the source data and the model's rules rather than merely editing XML until the exception disappears. Real data may be violating a rule that the application needs to clarify.

## 8. Common Mistakes

| Symptom | What to compare |
| --- | --- |
| Unable to find a matching constructor | Argument count, order, and Java types of the constructor vs. XML |
| Two string values placed in wrong positions | Order of `arg` elements, especially when they share the same `javaType` |
| Unable to read column | Final column label in the SELECT statement, including aliases |
| Constructor reports invalid data | Actual SQL values and conditions inside the constructor |
| Changed Mapper parameters yet result still fails | Separate input binding `#{...}` from output mapping |
| XML has both `resultType` and `resultMap` | Choose `resultMap` for a SELECT statement using this explicit configuration |

An easily overlooked mistake is changing the constructor from `(Long id, String sku, String name)` to `(Long id, String name, String sku)` while leaving positional XML unchanged. The Java types of the latter two arguments remain identical, so the object can still be instantiated successfully with misplaced data. Therefore, observing that an object exists is not enough; verify each value against its selected column.

## 9. Hands-On Practice

With the `ProductSnapshot` example, apply the following changes one by one in your learning environment:

1. Change the SQL alias of `product_id` to `product_key`, then update only the corresponding `column`.
2. Add a `String displayName` field to the constructor and add a `display_name` column to the query data; determine the exact position of the new `arg`.
3. Switch to a configuration with `name`, using explicit constructor names and changing the order of `arg` elements in XML.
4. Insert a row with `stock_quantity = NULL`, then explain why the current model can represent it.
5. Design the identifying key for `StockSnapshot` when one product exists across multiple warehouses.

The observation criterion is that every result value goes into the right argument, the object satisfies the constructor's rules, and the mapping remains easy to verify when SQL changes. The snippets in this lesson serve as guides for learning declarations; verification against your specific driver, configuration, and data should be performed in the application that uses them.
