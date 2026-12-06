# Handling SQL NULL When Constructors Reject Absent Values

Immutable objects are usually created through a single constructor. If the constructor rejects `null`, MyBatis cannot construct a valid object from a row where a required column is SQL `NULL`. This is a point where data semantics must be decided clearly: is missing data an error, a valid state, or allowed to be replaced by a specific default value?

This lesson shows how to preserve the validity rules of Java objects while maintaining explicit control over SQL and constructor mapping in MyBatis. The goal is not to force every query to return an object at all costs, but to ensure every created object carries the right domain meaning.

## 1. Three States to Distinguish

Suppose the application reads a product by identifier:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE id = #{id}
```

There are three distinct outcomes:

| State | Meaning | Typical handling |
| --- | --- | --- |
| No result row | Product not found | Return absent result or report not found at the service layer |
| Row exists, `unit_price` is SQL `NULL` | Product exists but price is undetermined | Preserve missing state or reject constructing an object requiring a price |
| Row exists, `unit_price = 0` | Product has a price of zero | Handle according to rules for zero price |

Replacing SQL `NULL` with `0` merges the last two states into one. If the system needs to distinguish "unpriced" from "free", that substitution loses domain information.

Similarly, `NULL`, an empty string, and a whitespace-only string are not inherently equivalent. `COALESCE(display_name, sku)` handles `NULL`; it does not automatically replace a whitespace-only name with `sku`.

## 2. The Constructor Is Where Immutable Objects Are Guarded

The following example uses a Java record and Java 17 or newer:

```java
package example;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductSnapshot(
        Long id,
        String displayName,
        BigDecimal unitPrice) {

    public ProductSnapshot {
        Objects.requireNonNull(id, "ProductSnapshot.id is required");
        Objects.requireNonNull(
                displayName, "ProductSnapshot.displayName is required");
        Objects.requireNonNull(
                unitPrice, "ProductSnapshot.unitPrice is required");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "ProductSnapshot.displayName must not be blank");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "ProductSnapshot.unitPrice must not be negative");
        }
    }
}
```

This record represents a product with enough data to be used in the domain. The constructor does not allow an object to be "created first, price added later." Once the object exists, consumers can rely on its invariants: it has an identifier, a name, and a non-negative price.

Using `Long` in the example clearly illustrates a reference value receiving `null` and being rejected by the constructor. In another design, `long` also fits a required identifier, though it cannot represent a missing state and requires mapping the constructor with the exact primitive type.

## 3. Declaring Constructor Mapping Explicitly

An explicit mapping specifies exactly which column goes into which parameter:

```xml
<mapper namespace="example.ProductMapper">

  <resultMap id="productSnapshotMap"
             type="example.ProductSnapshot">
    <constructor>
      <idArg column="id" javaType="java.lang.Long"/>
      <arg column="display_name" javaType="java.lang.String"/>
      <arg column="unit_price" javaType="java.math.BigDecimal"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="productSnapshotMap">
    SELECT id, display_name, unit_price
    FROM product
    WHERE id = #{id}
  </select>

</mapper>
```

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductSnapshot findById(@Param("id") long id);
}
```

The elements inside `<constructor>` here are declared in constructor parameter order: `Long`, `String`, `BigDecimal`. This mapping does not rely on parameter names retained by the compiler. `idArg` marks the identifying parameter in the result map; it does not check `NOT NULL` and does not generate fallback values.

If the query returns a row with `id = 42`, `display_name = 'Keyboard'`, `unit_price = NULL`, the execution flow can be pictured as:

```text
ResultSet row
    -> TypeHandler reads each column
    -> Argument array: [42L, "Keyboard", null]
    -> Invoke ProductSnapshot constructor
    -> Constructor rejects unitPrice = null
    -> Read operation fails
```

MyBatis may wrap instantiation failures inside mapping or data-access exceptions; when using Spring integration, the exception may be translated further. When diagnosing, inspect the cause chain to find the exception from the constructor rather than looking only at the outermost exception name.

A column absent from `SELECT` is not equivalent to a column holding SQL `NULL`. If `resultMap` references a column name missing from `ResultSet`, reading the column can fail right at the JDBC layer. Verify the column list and aliases before concluding domain data is missing.

## 4. Choose Policy Before Choosing Technique

There are four main approaches:

| Domain situation | Appropriate policy | Typical place to apply |
| --- | --- | --- |
| Price required yet current data lacks price | Reject and fix data or write paths | Constructor, service layer, and database constraints |
| Missing display name allowed to fall back to SKU | Normalize with a meaningful substitute value | SQL projection or data conversion step |
| Data is in draft stage, price may be absent | Explicitly represent the missing state | Read data model or different domain type |
| API only asks for priced products | Query only rows satisfying the condition | `WHERE` clause, matching the API contract |

Do not decide based on which technique takes the fewest lines of code. Policy must answer the question: after mapping finishes, can the application still distinguish the states the domain cares about?

## 5. Keep the Failure When Data Violates Required Rules

If every sellable product must have a price, having the constructor reject `null` is the right behavior. Do not make the constructor more permissive merely so the query succeeds.

Long-term handling typically consists of:

1. Identifying and repairing existing rows missing required data.
2. Blocking product creation or update flows when corresponding rules are not met.
3. Adding appropriate database constraints, such as `NOT NULL` for columns truly required on every row.
4. Keeping checks in the constructor to guard objects created outside MyBatis as well.

A `NOT NULL` constraint does not eliminate every source of `NULL`. A column from the right-hand table in a `LEFT JOIN` can still appear as `NULL` when there is no matching row, even if that column is declared `NOT NULL` in the base table.

Example:

```sql
SELECT p.id,
       p.display_name,
       price.unit_price
FROM product p
LEFT JOIN product_price price ON price.product_id = p.id
WHERE p.id = #{id}
```

If a product has no price record yet, the result still contains the product row with `price.unit_price = NULL`. In that case, choose one behavior explicitly: return a model for an unpriced product, report insufficient data for sale, or query only priced products. You cannot look only at the column definition in `product_price` to claim the constructor will always receive a non-`null` value.

## 6. Use COALESCE When a Substitute Value Is Accepted by the Domain

Suppose display rules specify: if `display_name` is `NULL`, use `sku` as the name. Meanwhile, `sku` is guaranteed to hold a valid value. In that case, you can normalize directly in the projection:

```xml
<select id="findById" resultMap="productSnapshotMap">
  SELECT id,
         COALESCE(display_name, sku) AS display_name,
         unit_price
  FROM product
  WHERE id = #{id}
</select>
```

The `display_name` alias preserves the contract with `resultMap`. The value passed into the constructor is now either the display name or the SKU according to an explicit rule.

Conditions to keep in mind:

- If both `display_name` and `sku` are `NULL`, `COALESCE` still returns `NULL`.
- If `display_name` is a blank string, the expression above still returns that blank string. If the rule treats blank strings as missing, add normalization appropriate to your database engine and content-preservation requirements.
- When arguments have different data types, verify the database's type-inference rules; for numeric expressions, `CAST` may be needed to preserve desired type and precision.
- Default values in a projection affect only read results, not the underlying stored data.

Do not apply mechanically:

```sql
COALESCE(unit_price, 0) AS unit_price
```

This expression is valid only if the domain explicitly defines missing price as zero price. If `NULL` means "not yet priced", it produces an object that looks valid yet carries wrong information.

Similarly, `DEFAULT` in a column definition primarily serves write operations per database rules. It does not automatically replace existing `NULL` values in queries, nor does it prevent `LEFT JOIN` from producing absent values on unmatched rows.

## 7. Use an Intermediate Data Object When Missing Information Must Be Preserved

If a table stores both draft products and sellable products, a constructor requiring a price on every row is too narrow for reading raw data. You can separate two models:

- `ProductRow`: data read from SQL, allowing incomplete states to be represented.
- `ProductSnapshot`: domain object instantiated only when complete data is present.

```java
package example;

import java.math.BigDecimal;

public record ProductRow(
        Long id,
        String sku,
        String displayName,
        BigDecimal unitPrice) {
}
```

A record remains immutable even if some components allow `null`. Immutability means state cannot be changed after initialization; it does not mean every component is required to be non-null.

Mapping the raw data:

```xml
<resultMap id="productRowMap" type="example.ProductRow">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="display_name" javaType="java.lang.String"/>
    <arg column="unit_price" javaType="java.math.BigDecimal"/>
  </constructor>
</resultMap>

<select id="findRowById" resultMap="productRowMap">
  SELECT id, sku, display_name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface ProductRowMapper {
    ProductRow findRowById(@Param("id") long id);
}
```

Then convert at the domain boundary:

```java
package example;

import java.util.Optional;

public final class ProductReader {
    private final ProductRowMapper mapper;

    public ProductReader(ProductRowMapper mapper) {
        this.mapper = mapper;
    }

    public Optional<ProductSnapshot> findSellableById(long id) {
        ProductRow row = mapper.findRowById(id);
        if (row == null) {
            return Optional.empty();
        }

        if (row.id() == null) {
            throw new IllegalStateException(
                    "Product query returned a row without an id");
        }
        if (row.unitPrice() == null) {
            throw new IllegalStateException(
                    "Product " + row.id() + " has no price");
        }

        String name = row.displayName();
        if (name == null || name.isBlank()) {
            name = row.sku();
        }
        if (name == null || name.isBlank()) {
            throw new IllegalStateException(
                    "Product " + row.id() + " has no usable name");
        }

        return Optional.of(new ProductSnapshot(
                row.id(), name, row.unitPrice()));
    }
}
```

This example clearly specifies: no product returns `Optional.empty()`; a product without a price throws an error; missing or blank name falls back to `sku`. The `ProductSnapshot` constructor still re-checks validity rules, including non-negative price.

The policy treating blank names as missing in the Java code is broader than the SQL `COALESCE` policy earlier. When choosing an implementation for an application, align the actual policy and test the corresponding cases.

If the API must also return draft products, return a read model suited for draft state or a result type distinguishing states, rather than forcing every row into a `ProductSnapshot` requiring a full price.

## 8. Wrappers, Primitives, and Optional Do Not Replace Domain Decisions

### Wrappers Help Preserve the Signal of Absence

`Integer`, `Long`, and `Boolean` can hold `null`; `int`, `long`, and `boolean` cannot. A wrapper type in an intermediate data model lets you distinguish `NULL` from `0` or `false` before converting into a domain object.

Do not change a parameter from `Long` to `long` hoping `NULL` automatically becomes `0`. A constructor taking a primitive cannot receive a `null` argument; instantiation can fail. Conversely, some primitive JDBC reads can return `0` for SQL `NULL`, causing custom code to lose the signal of absence if not checked properly.

When using a primitive constructor in MyBatis, pay attention to the declared type of `<arg>`. For example, the `_long` alias represents primitive `long`, while the `long` alias represents wrapper `Long`. Declaring the wrong type can prevent MyBatis from finding the right constructor, independent of SQL `NULL`.

### Optional Fits at Meaningful Boundaries

`Optional<ProductSnapshot>` in the service example represents not finding a product. It does not represent a product existing without a price.

If you want to expose `Optional<BigDecimal>` in a read model's API, you can derive it from a nullable value in Java:

```java
public Optional<BigDecimal> priceIfPresent() {
    return Optional.ofNullable(unitPrice);
}
```

This can be an additional method on `ProductRow`, importing `java.util.Optional`. Do not merely change a constructor parameter to `Optional<BigDecimal>` and expect MyBatis to automatically wrap every numeric column into `Optional`. Mapping a column value into `Optional` requires dedicated handling; it differs from supporting `Optional` as the return type of a mapper method.

## 9. Role and Limits of TypeHandler

TypeHandler is suited for converting representations between JDBC and Java, such as converting a string code into a value object or converting a temporal type by convention. A TypeHandler can also define a rule for SQL `NULL`, though that rule must suit every place the handler is applied.

When writing a handler that reads a primitive JDBC type, preserve the `NULL` signal:

```java
@Override
public Integer getNullableResult(
        java.sql.ResultSet rs, String columnName)
        throws java.sql.SQLException {
    int value = rs.getInt(columnName);
    return rs.wasNull() ? null : value;
}
```

This is just one method in a custom handler for `Integer`; a complete handler must also implement index-based reading, `CallableStatement` reading, and parameter-setting methods per its base class. In current MyBatis `BaseTypeHandler`, the read implementation is responsible for handling SQL `NULL` properly; do not assume the base class automatically calls `wasNull()` after custom methods.

If `wasNull()` is omitted, both SQL `NULL` and `0` can become `Integer.valueOf(0)`. A constructor checking `null` can then no longer detect missing data.

Do not register a global handler turning every numeric `NULL` into `0` just to fix one query. It can corrupt the semantics of amounts, quantities, rates, and statistics in other mappers. If a rule belongs only to one specific projection, expressing it directly in SQL or in the domain conversion step is easier to read and test.

## 10. Settings That Do Not Solve a Null-Rejecting Constructor on Their Own

| Setting or technique | Actual role | Why it does not replace missing-data policy |
| --- | --- | --- |
| `callSettersOnNulls` | Controls calling setters or putting null values into maps during property mapping | Does not supply default values for immutable constructor parameters |
| `jdbcType` in `#{...}` | Assists SQL parameter binding, especially when a parameter is null | Does not modify SQL `NULL` returned from `SELECT` |
| `javaType` in `<arg>` | Selects parameter type and assists TypeHandler selection | Does not turn missing data into a valid value |
| `returnInstanceForEmptyRow` | Affects returning an object for a row where all mapped values are null | Does not help the constructor receive required data; may trigger instantiation with all nulls |
| No-arg constructor and setters | Enables mutable mapping | Does not automatically enforce the validity conditions of an immutable design |

Exercise special caution with rows where all mapped columns are `NULL`: depending on settings and mapping path, MyBatis may treat the result as `null` instead of creating an object. A projection that includes a non-null identifier usually helps distinguish "an actual row exists" from absent values caused by a join. In all cases, object-creation settings should not be used to mask an unclear data contract.

## 11. Filter NULL Only When the Query Contract Permits It

If the method is defined as "find a priced product", adding a filter condition is reasonable:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE id = #{id}
  AND unit_price IS NOT NULL
```

However, after this change, an empty result can carry two meanings: the product does not exist, or the product exists without a price. If the application needs to return two distinct messages, this query drops necessary information and should be replaced by an appropriate read model or status query.

With a `LEFT JOIN`, `WHERE price.unit_price IS NOT NULL` also eliminates product rows lacking prices on the joined side. Evaluate against the result set the API intends to return rather than adding filters just to avoid constructor errors.

## 12. Scenarios to Test

A valuable mapping test should run against the project's database or an environment with matching behavior for key data types. Testing only `new ProductSnapshot(...)` does not verify that SQL projection, aliases, JDBC, and `resultMap` work together properly.

| Data or query | What to verify |
| --- | --- |
| No row matching `id` | Absent result is distinguished from data error |
| All required fields valid | MyBatis invokes the right constructor and preserves values |
| `unit_price = NULL` | Policy of rejection or preserving missing state is enforced, never silently becoming `0` |
| `unit_price = 0` | Zero price is handled as an actual value |
| `display_name = NULL`, valid `sku` | Receives substitute value properly if policy allows |
| Name is a blank string | Result matches the chosen normalization rule |
| No matching row in `LEFT JOIN` | Does not assume base-table `NOT NULL` prevents null in the result |
| Custom TypeHandler present | SQL `NULL` is still recognized properly before conversion |

When asserting exceptions, verify the cause relates to the expected required field or domain error. Making tests depend verbatim on every wrapping exception layer easily breaks tests when integration changes while domain behavior remains right.

## 13. Steps to Apply to an Existing Mapper

1. Identify which columns or expressions can return SQL `NULL`, including from joins and computed expressions.
2. Document what each missing value means for the object being built.
3. Inspect `resultMap`, constructor parameter order and types; verify column names or aliases exist.
4. Choose to keep the failure, use a meaningful default, retain missing state via an intermediate model, or filter rows per the query contract.
5. Keep the constructor guarding the final invariants of the domain object.
6. Test at least three cases: no row, a row containing SQL `NULL`, and a row containing a valid boundary value such as `0`.

When a constructor rejects absent values, a mapping error is a signal to reconcile the contract between SQL and the domain. The right solution clarifies that contract, preserves required states, and creates an immutable object only when its invariants are met.
