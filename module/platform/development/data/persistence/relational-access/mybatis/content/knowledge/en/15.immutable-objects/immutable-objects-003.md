# Matching Constructor Argument Names, Order, and Types

## 1. Why All Three Factors Must Be Checked

An immutable object typically receives its initial data through a constructor and provides no setters. When reading data with MyBatis, constructor mapping must answer three questions accurately: which column to take the value from, which argument to place the value into, and which Java type to use to invoke the constructor.

A query running successfully does not prove the object was instantiated correctly. If two arguments of the same type are swapped, Java can still construct the object, yet the domain semantics are already wrong. For instance, origin warehouse code and destination warehouse code are both `String`; swapping them causes no type error.

This lesson focuses on explicit `<constructor>` in `resultMap`. The goal is to read a constructor signature and write out a reconciliation table between SQL results, XML declarations, and Java arguments before debugging other parts of the Mapper.

## 2. Three Types of Names Have Different Responsibilities

Consider the following inventory read model:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public final class StockSummary {
    private final Long warehouseId;
    private final String sku;
    private final Integer availableQty;

    public StockSummary(
            @Param("warehouseId") Long warehouseId,
            @Param("sku") String sku,
            @Param("availableQty") Integer availableQty) {
        this.warehouseId = warehouseId;
        this.sku = sku;
        this.availableQty = availableQty;
    }

    public Long getWarehouseId() {
        return warehouseId;
    }

    public String getSku() {
        return sku;
    }

    public Integer getAvailableQty() {
        return availableQty;
    }
}
```

Suppose the SQL result has one row:

| warehouse_id | sku | available_qty |
| --- | --- | --- |
| 71 | BOOK-JAVA | 18 |

The reconciliation table should be:

| Position in constructor | Argument name | Java type | Result column label | Example value |
| --- | --- | --- | --- | --- |
| 1 | `warehouseId` | `Long` | `warehouse_id` | `71L` |
| 2 | `sku` | `String` | `sku` | `"BOOK-JAVA"` |
| 3 | `availableQty` | `Integer` | `available_qty` | `18` |

`column` in XML identifies the column or column label of the query result. `name` identifies the constructor parameter name when using name-based mapping. `javaType` specifies the Java type of the argument. Field names, parameter names, and column names can differ; the Mapper author must connect them deliberately. [MyBatis documentation on constructor](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

In the example, `@Param` is placed on the **constructor** parameters. This annotation is not the annotation on a Mapper method used to name query input data; where the annotation is placed determines which target it describes.

## 3. Positional Mapping

When `name` is not declared, keep the order of constructor elements aligned with the Java signature:

```xml
<resultMap id="stockSummaryByPosition"
           type="example.inventory.StockSummary"
           autoMapping="false">
  <constructor>
    <idArg column="warehouse_id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="available_qty" javaType="java.lang.Integer"/>
  </constructor>
</resultMap>

<select id="findSummaryByPosition"
        resultMap="stockSummaryByPosition">
  SELECT available_qty, sku, warehouse_id
  FROM inventory_stock
  WHERE warehouse_id = #{warehouseId}
    AND sku = #{sku}
</select>
```

The argument type sequence here is `(Long, String, Integer)`. The XML elements are written in that order to match the declared constructor. `idArg` still occupies one argument position; it simultaneously marks the identifying component in result mapping.

Note that the column order in `SELECT` is `available_qty`, `sku`, `warehouse_id`. The explicit mapping above still links each value via `column`; SQL column order is not the constructor argument order in this example. There is no need to reorder SQL columns just to mimic the Java signature.

Conversely, if you keep `idArg` first but swap the two `arg` elements to `available_qty`, `sku` without argument names, the type sequence becomes `(Long, Integer, String)`. It no longer describes `StockSummary`'s constructor. The fact that a numeric value could be assigned or converted in an ordinary Java expression is not evidence that MyBatis can find the right constructor signature via reflection.

## 4. Mapping by Argument Name

With constructor parameter names available, you can specify `name` explicitly for every argument:

```xml
<resultMap id="stockSummaryByName"
           type="example.inventory.StockSummary"
           autoMapping="false">
  <constructor>
    <idArg name="warehouseId"
           column="warehouse_id"
           javaType="java.lang.Long"/>
    <arg name="availableQty"
         column="available_qty"
         javaType="java.lang.Integer"/>
    <arg name="sku"
         column="sku"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

The XML order is intentionally written differently from the constructor order. The names `availableQty`, `warehouseId`, and `sku` are the ones declared with `@Param` in the Java class. MyBatis supports name matching to reorder mappings to the corresponding constructor; `ResultMap` construction also validates the compatibility of argument names and types. [Official ResultMap source](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/mapping/ResultMap.html).

Name matching still requires the right type. `name="warehouseId"` paired with `javaType="java.lang.String"` does not describe the `Long warehouseId` parameter in the example. A right name does not compensate for a wrong type.

There are two ways to provide names that MyBatis can use in this case: put `@Param` on constructor parameters, or preserve actual parameter names when compiling with `-parameters` and enabling `useActualParamName`. The example in this lesson chooses `@Param` so the link is immediately visible in source code. [Guide to constructor mapping by name](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

If you choose actual names from bytecode, ensure the compiler setting is applied in the running build. Seeing the name `warehouseId` in the IDE source code does not prove reflection receives that name in the deployed artifact. The impact of parameter name information during compilation must be checked separately when using that option.

## 5. Do Not Conflate Java Types and JDBC Types

The following three layers of information appear together yet answer different questions:

| Information | Question to answer | Example |
| --- | --- | --- |
| SQL column type or label | Which value is returned by the query? | `available_qty` |
| JDBC type | What kind of data does the driver represent the column as? | `INTEGER` |
| Java argument type | What object or value type does the constructor expect? | `java.lang.Integer` |

In `javaType`, use the fully qualified class name when you want to avoid alias confusion:

```xml
<arg column="available_qty" javaType="java.lang.Integer"/>
```

For a constructor taking primitive `int`, you can represent the primitive type with the `_int` alias:

```xml
<arg column="available_qty" javaType="_int"/>
```

In MyBatis's built-in alias system, `int` maps to `Integer`, while `_int` maps to primitive `int`; similarly, distinguish `long` and `_long`. Therefore, do not read `javaType="int"` intuitively as guaranteed to mean Java primitive `int`. [MyBatis type alias table](https://mybatis.org/mybatis-3/configuration.html#typeAliases).

The following constructor example has a different signature from the original:

```java
public StockSummary(Long warehouseId, String sku, int availableQty) {
    // ...
}
```

When changing the class to this signature, you must re-verify the mapping, `SQL NULL` cases, and the domain rules for stock quantity. A primitive cannot represent `null`; a wrapper allows representing absence, though the application still needs to decide whether absence is valid. Do not turn `null` into `0` solely to avoid an error if the two values carry different meanings.

`TypeHandler` is responsible for reading a JDBC value into the appropriate Java type. If you need a dedicated domain type such as `Sku`, declare the handler and constructor for that type itself; changing only the `javaType` string does not automatically create a way to turn a `VARCHAR` column into a domain object.

## 6. Swapping Same-Type Arguments Is Harder to Spot Than Constructor Errors

Consider a shipping route display model:

```java
package example.shipping;

import org.apache.ibatis.annotations.Param;

public final class RouteLabel {
    private final String originCode;
    private final String destinationCode;

    public RouteLabel(
            @Param("originCode") String originCode,
            @Param("destinationCode") String destinationCode) {
        this.originCode = originCode;
        this.destinationCode = destinationCode;
    }

    public String getOriginCode() {
        return originCode;
    }

    public String getDestinationCode() {
        return destinationCode;
    }
}
```

A positional mapping written incorrectly:

```xml
<resultMap id="wrongRoute" type="example.shipping.RouteLabel">
  <constructor>
    <arg column="destination_code" javaType="java.lang.String"/>
    <arg column="origin_code" javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Suppose the data is `origin_code='SGN'`, `destination_code='HAN'`. The type sequence is still `(String, String)`, so the constructor signature gives no hint of the swapped semantics. The object ends up carrying `originCode="HAN"` and `destinationCode="SGN"`.

A mapping that expresses intent more clearly is:

```xml
<resultMap id="routeLabel" type="example.shipping.RouteLabel"
           autoMapping="false">
  <constructor>
    <arg name="originCode" column="origin_code"
         javaType="java.lang.String"/>
    <arg name="destinationCode" column="destination_code"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

However, declaring names does not replace domain verification. If the author pairs `name="originCode"` with `column="destination_code"`, the mapping still expresses the wrong intent. Check the `column → name` pairing as well, not just whether the XML has all attributes present.

## 7. Distinguishing Explicit and Automatic Constructor Mapping

The examples in this lesson all use `<constructor>` with individual `arg` or `idArg` elements. When a query uses `resultType` and relies on constructor auto-mapping, constructor selection, name recognition, and column matching also depend on the corresponding settings.

`argNameBasedConstructorAutoMapping` is a setting intended for name-based constructor auto-mapping. Do not use this setting to assume that all issues in an explicit `<constructor>` are handled. Similarly, `useActualParamName` describes the ability to use actual parameter names; it does not fix a misspelled `name` in XML. [MyBatis settings list](https://mybatis.org/mybatis-3/configuration.html#settings).

For an immutable read model requiring a clear contract between SQL and Java, a reconciliation table along with an explicit `resultMap` is an easy-to-verify starting point. Only after the contract is right should you consider reducing declarations with automatic mechanisms in suitable queries.

## 8. How to Isolate Mapping Failures

Read the error message along with the mapped statement name and `resultMap` in use, then check in the order data flows through:

1. **Confirm the result class.** `type` must point to the deployed class, including package and artifact version.
2. **Record the constructor signature.** List the argument count, order, names, and actual types; watch out for wrappers, primitives, and overloads.
3. **Verify the SQL result.** Every `column` must exist under the returned label; JOIN queries should use clear aliases to avoid duplicate labels.
4. **Verify the mapping.** Without `name`, check the XML order. With `name`, check name availability, exact spelling, and accompanying type.
5. **Inspect actual values.** A row with `NULL`, a value exceeding numeric type range, or an invalid domain code can cause object creation to fail even when the signature is right.
6. **Inspect the constructor.** If the constructor intentionally throws an exception when data violates an invariant, read the root cause instead of concluding MyBatis could not find the constructor.

| Observed symptom | What to check first |
| --- | --- |
| Unable to find matching constructor | Argument count, type sequence, wrapper/primitive, overloads |
| Reports argument name not found | `name`, `@Param`, name metadata in the build |
| Object created but two values are swapped | `column → argument` link, especially same-type arguments |
| Fails only on certain records | `NULL`, value range, handler, and constructor checks |
| Works in IDE but fails in deployed environment | Artifact, classpath, and parameter-name retention configuration |

## 9. Designing Verification Data Capable of Catching Swaps

When preparing integration tests for a Mapper, choose data that distinguishes each role. Having both warehouse codes equal to `"A"` hides positional swaps; `"SGN"` and `"HAN"` let you verify each field clearly.

For `StockSummary`, a set of expectations can be expressed as:

```java
StockSummary summary = mapper.findSummaryByPosition(71L, "BOOK-JAVA");

// Illustrative assertions to perform in the application's test suite:
assertEquals(Long.valueOf(71L), summary.getWarehouseId());
assertEquals("BOOK-JAVA", summary.getSku());
assertEquals(Integer.valueOf(18), summary.getAvailableQty());
```

Checking only `summary != null` does not confirm the reconciliation table. Beyond normal rows, select `NULL` scenarios matching the schema, distinct strings for same-type arguments, and boundary values for numeric types. Each case aims to verify part of the SQL–constructor contract, not merely that the query returns a row.

## 10. Checklist When Modifying a Constructor or Mapper

- Every constructor argument has a clear value source from the query result.
- `column` matches the column label; `name` matches the Java parameter when using name matching.
- Positional mapping preserves the exact argument order of the constructor signature.
- Name-based mapping provides available names and appropriate types for each argument.
- `javaType` accurately distinguishes primitives, wrappers, and domain types.
- `NULL` data aligns with the Java model and the object's invariants.
- Same-type arguments are verified using distinguishable values.
- When changing a constructor, treat XML, handlers, and expected data as parts of the same data-access contract.
