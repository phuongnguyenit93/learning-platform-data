# Mapping Java Records and Verifying the Selected Constructor

## 1. A Record Is an Output Data Contract

A catalog read query can return a small model consisting of an identifier, SKU, and unit price. A Java record represents this model concisely:

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductRow(Long id, String sku, BigDecimal unitPrice) {
}
```

A record has a standard constructor, called the *canonical constructor*, matching the component list in its declaration. In the example above, the signature is `ProductRow(Long, String, BigDecimal)`. The accessors are `id()`, `sku()`, and `unitPrice()`. These characteristics are described in [Oracle's Record Classes guide](https://docs.oracle.com/en/java/javase/21/language/records.html).

Records fit read results with a clear structure. When bringing them into MyBatis, determine how the record is created from a result row and verify each value goes into the right component. The `record` keyword in Java does not by itself describe SQL column labels, JDBC type conversions, or rules for selecting an additional constructor.

This lesson uses Java 17 or newer and MyBatis 3 APIs. When applying in a project, verify the MyBatis version actually loaded at runtime, including the version managed by Spring Boot Starter. The examples below focus on single-row read results without configuring an entire application or database.

## 2. Start with Explicit Constructor Mapping

To make reconciliation straightforward, declare all canonical constructor arguments in `resultMap`:

```xml
<resultMap id="productRowMap"
           type="com.example.catalog.ProductRow"
           autoMapping="false">
  <constructor>
    <idArg column="product_id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="unit_price" javaType="java.math.BigDecimal"/>
  </constructor>
</resultMap>
```

The elements in the order `Long`, `String`, `BigDecimal` match the canonical constructor signature. `column` points to the label in the SQL result. Constructor mapping configuration is documented by MyBatis in the [constructor section of Mapper XML](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

| SQL result | Argument type | Example component |
| --- | --- | --- |
| `product_id` | `java.lang.Long` | `id` |
| `sku` | `java.lang.String` | `sku` |
| `unit_price` | `java.math.BigDecimal` | `unitPrice` |

Java Mapper:

```java
package com.example.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

Complete XML Mapper:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductMapper">
  <resultMap id="productRowMap"
             type="com.example.catalog.ProductRow"
             autoMapping="false">
    <constructor>
      <idArg column="product_id" javaType="java.lang.Long"/>
      <arg column="sku" javaType="java.lang.String"/>
      <arg column="unit_price" javaType="java.math.BigDecimal"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="productRowMap" useCache="false">
    SELECT product_id, sku, unit_price
    FROM catalog_product
    WHERE product_id = #{id}
  </select>
</mapper>
```

In this example, `autoMapping="false"` keeps the result contract to the exact three constructor declarations. `useCache="false"` prevents an observational read from pulling results from the second-level cache; when observing, open a fresh session to avoid results already held in the session's local cache.

Choosing the SQL remains the application's responsibility. If only three values are needed, the SELECT statement should explicitly show those three columns so readers can reconcile them with the output type.

## 3. A Compact Constructor Is Still the Canonical Constructor

A record can validate data before completing initialization:

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductRow(Long id, String sku, BigDecimal unitPrice) {
    public ProductRow {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be non-negative");
        }
    }
}
```

The `public ProductRow { ... }` block is the compact syntax of the canonical constructor. It still accepts three parameters matching the component list. In this syntax, the compiler performs field assignments after the body; do not add lines such as `this.id = id` as when writing a full standard constructor. [Oracle describes compact constructors and component assignment](https://docs.oracle.com/en/java/javase/21/language/records.html).

With the model above, the query must provide valid values for all three components. If a data row has `unit_price = NULL`, instantiation can fail per the model's own condition. Distinguish this situation from no row matching `WHERE`, where a single-result lookup method can return `null`.

Deciding to reject `null` values is the example's choice. Another model might allow absence on certain components using wrappers or appropriate reference types. Before using a primitive like `long`, determine clearly whether the source column can hold SQL `NULL`, even when the column comes from a `LEFT JOIN` branch.

## 4. When a Record Has an Additional Constructor

Suppose the same record provides a convenience constructor for direct Java callers:

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductRow(Long id, String sku, BigDecimal unitPrice) {
    public ProductRow {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be non-negative");
        }
    }

    public ProductRow(Long id, String sku) {
        this(id, sku, new BigDecimal("0.00"));
    }
}
```

Now the class has two signatures:

```text
ProductRow(Long, String, BigDecimal)  // canonical
ProductRow(Long, String)              // additional
```

The two call paths carry different meanings. The three-argument call preserves the unit price provided by the caller. The two-argument call creates a default value according to the convenience constructor's convention. In a real application, only provide such a default value when the domain model permits it.

The `resultMap` from earlier still declares three arguments with specific types, so it describes the three-parameter signature. When changing the model or query, review this contract itself. Do not rely on assuming the framework always chooses the canonical constructor simply because the target type is a record.

MyBatis has separate execution paths for explicit constructor mapping and automatic constructor mapping; the `createResultObject` source shows reading constructor mappings first before falling back to the automatic path when no mappings exist. You can verify this in [DefaultResultSetHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.html).

## 5. Verifying with Data That Distinguishes Both Instantiation Paths

A row with a price of zero does not distinguish the two-argument constructor from the three-argument constructor in the example above. Use data with a non-zero price:

```sql
CREATE TABLE catalog_product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL
);

INSERT INTO catalog_product (product_id, sku, unit_price)
VALUES (701, 'REC-701', 125000.50);
```

After creating `SqlSessionFactory`, registering the Mapper/XML, and preparing the data in a practice database, a small verification check can be used:

```java
import java.math.BigDecimal;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class RecordMappingProbe {
    private RecordMappingProbe() {
    }

    public static void verify(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            ProductRow row = session.getMapper(ProductMapper.class)
                    .findById(701L);

            if (row == null) {
                throw new AssertionError("Expected row 701");
            }
            if (!Long.valueOf(701L).equals(row.id())) {
                throw new AssertionError("Wrong id: " + row.id());
            }
            if (!"REC-701".equals(row.sku())) {
                throw new AssertionError("Wrong sku: " + row.sku());
            }
            BigDecimal expected = new BigDecimal("125000.50");
            if (expected.compareTo(row.unitPrice()) != 0) {
                throw new AssertionError("Wrong price: " + row.unitPrice());
            }
        }
    }
}
```

In the code above, `ProductRow` and `ProductMapper` are placed in the same package as the probe class or imported from `com.example.catalog`. The snippet assumes `factory` points to the database containing row `701`; it does not create the schema, connections, or register resources.

Comparing `BigDecimal` with `compareTo` checks the numeric value here. If the domain also requires a specific scale, add a separate scale check instead of implicitly treating all representations as equivalent.

This verification provides evidence that SQL data entered all three components and the actual price was not replaced by the two-argument constructor's default. It is not general proof for every query or every configuration version. Add rows with clearly distinct data, nullable columns, and missing-row cases matching the real query scope.

## 6. Observing the Constructor at Runtime

When you need to know the exact call path, a debugger lets you observe it directly:

1. Set breakpoints on the compact/canonical constructor and on the additional constructor.
2. Open a new `SqlSession` and execute only the query you want to observe.
3. At the canonical breakpoint, inspect the three parameters and the call stack.
4. Check whether the additional constructor was called.

A record's additional constructor must delegate to another constructor. Thus, simply seeing the canonical breakpoint hit is not enough to confirm that canonical was the entry point chosen by MyBatis. Inspect the call stack: if the call goes through the two-parameter constructor, the canonical constructor still runs afterward via `this(...)`.

With explicit constructor mapping, you can set an additional breakpoint in `DefaultResultSetHandler.createParameterizedResultObject` in the exact source matching your dependency version. Observe `constructorArgTypes` and `constructorArgs` right before the ObjectFactory call. For the main example, the expected lists are:

```text
constructorArgTypes:
  java.lang.Long
  java.lang.String
  java.math.BigDecimal

constructorArgs:
  701
  REC-701
  125000.50
```

This is a diagnostic technique in a development environment. Internal method names and implementation details should be checked against the exact version's source; do not rely on them as an application API contract.

Java reflection such as `ProductRow.class.getDeclaredConstructors()` only tells you which constructors exist. The order in the reflected array should not be treated as the mapping's priority order. To know which constructor was used, observe actual object instantiation or gather evidence from behavior that distinguishes the paths.

## 7. If Choosing Constructor Auto-Mapping

A SELECT statement using `resultType` can let MyBatis infer how to build the result when no constructor mapping is supplied. For a record with multiple constructors, `@AutomapConstructor` allows designating one constructor for the auto-mapping path. This annotation belongs to the auto-mapping path; it does not override `column`/`javaType` written inside `<constructor>`.

The following example separately illustrates the auto-mapping option:

```java
package com.example.catalog;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.AutomapConstructor;

public record ProductAutoRow(Long id, String sku, BigDecimal unitPrice) {
    @AutomapConstructor
    public ProductAutoRow {
    }

    public ProductAutoRow(Long id, String sku) {
        this(id, sku, new BigDecimal("0.00"));
    }
}
```

If using name-based auto-mapping, the corresponding configuration is:

```xml
<settings>
  <setting name="argNameBasedConstructorAutoMapping" value="true"/>
</settings>
```

```xml
<select id="findAutoById"
        resultType="com.example.catalog.ProductAutoRow"
        useCache="false">
  SELECT product_id AS id,
         sku,
         unit_price AS unitPrice
  FROM catalog_product
  WHERE product_id = #{id}
</select>
```

To use this example, declare an additional Mapper method returning `ProductAutoRow` named `findAutoById` with parameter `@Param("id")`. The SQL explicitly sets aliases matching the component names. The `argNameBasedConstructorAutoMapping` setting was introduced in MyBatis 3.5.10 and defaults to `false`, per the [settings documentation](https://mybatis.org/mybatis-3/configuration.html#settings). Projects on older versions need to choose a mechanism compatible with that version.

When keeping positional column auto-mapping, changing the order of SELECT columns can change which argument receives the data. Therefore, clearly determine whether you are using positional mapping, name-based auto-mapping, or explicit `<constructor>` before modifying queries. Turning on `mapUnderscoreToCamelCase` alone does not mean all constructor mapping mechanisms switch to matching by name.

## 8. Signs to Check

| Sign | What to inspect |
| --- | --- |
| Error creating record | Constructor signature, column count, Java types, and TypeHandlers |
| Object exists but values are wrong | Reconcile each component with source data, especially same-type columns |
| Price becomes the default | Observe the additional constructor and the configuration actually in use |
| Canonical breakpoint runs yet doubts remain | Inspect the call stack and forwarding constructor breakpoint |
| Reordering SELECT breaks data | Check positional constructor auto-mapping |
| Query never hits breakpoint | Check cache, execution branch, and the Mapper/query being called |
| `getSku()`-style getter does not exist | Use the record accessor `sku()` in Java code |

A record only guarantees that component fields are not reassigned after initialization. If a component is a mutable `List`, decide on copying and controlling nested data in the model. The example in this lesson uses `Long`, `String`, and `BigDecimal` to keep constructor observation simple.

## 9. Hands-On Practice

Add a `String displayName` component with a value distinct from SKU, then update the constructor mapping and SELECT. Observe both string values to catch mis-mapping even when Java types are identical. Next, reorder the SELECT columns in both the explicit constructor mapping version and the positional auto-mapping version, and note why the results differ.

Finally, keep the additional constructor in the record and use a debugger to confirm MyBatis's entry point. The required evidence is the actual SELECT statement executed, the right argument list, correct data in each component, and a call stack showing the expected initialization path. The code snippets in this lesson are guides for verification in a practice application; they have not been run against a specific project's configuration or driver.
