# Constructor Mapping with @ConstructorArgs and @Arg

Immutable objects are typically constructed with all their data upfront in a constructor and provide no setters. In MyBatis, `@ConstructorArgs` and `@Arg` let you describe how SQL columns are read to build the argument list for that constructor.

This mapping approach preserves a Java design where objects are valid from the moment of instantiation, while keeping full control over SQL and explicit data types at the JDBC boundary.

## 1. Property Mapping vs. Constructor Mapping

For a JavaBean, the mapping process can be pictured as:

```text
Create object
    -> Assign id
    -> Assign displayName
    -> Assign unitPrice
```

With constructor mapping, the flow is:

```text
Read id, display_name, unit_price
    -> Convert to Long, String, BigDecimal
    -> Invoke constructor with all arguments
    -> Receive initialized object
```

`@Result(property = "displayName", ...)` describes a target property. By contrast, `@Arg(column = "display_name", ...)` inside `@ConstructorArgs` describes an argument used to invoke the constructor. When you need to make constructor parameter order and types explicit, use constructor annotations rather than relying on reflection-based property access.

## 2. A Complete Immutable Class

Suppose the `product` table has columns `id`, `display_name`, and `unit_price`. The Java model is:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductSnapshot {
    private final Long id;
    private final String displayName;
    private final BigDecimal unitPrice;

    public ProductSnapshot(
            Long id,
            String displayName,
            BigDecimal unitPrice) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.displayName = Objects.requireNonNull(
                displayName, "displayName is required");
        this.unitPrice = Objects.requireNonNull(
                unitPrice, "unitPrice is required");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

The class has no no-arg constructor and no setters. Its components `Long`, `String`, and `BigDecimal` are also immutable types, so callers cannot mutate their contents to alter the snapshot's internal state.

If a model contains lists, arrays, or mutable objects, `final` alone is not enough. The constructor also needs to protect stored references, such as copying input data appropriately. Constructor mapping constructs the object; it does not automatically make the entire object graph immutable.

## 3. Declaring @ConstructorArgs in Order

Mapper for the class above:

```java
package example.persistence;

import example.model.ProductSnapshot;
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        WHERE id = #{id}
        """)
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "display_name", javaType = String.class),
        @Arg(column = "unit_price", javaType = BigDecimal.class)
    })
    ProductSnapshot findById(@Param("id") long id);
}
```

The example uses text blocks, available since Java 15; the string validation in the model uses `String.isBlank()`, available since Java 11. For older Java versions, adapt the syntax or APIs accordingly.

The `@Arg` annotations without `name` in this example are ordered to match the constructor:

| Position | Result Column | Java Type | Constructor Parameter |
| --- | --- | --- | --- |
| 1 | `id` | `Long` | `id` |
| 2 | `display_name` | `String` | `displayName` |
| 3 | `unit_price` | `BigDecimal` | `unitPrice` |

Column order in `SELECT` does not have to match parameter order, because each `@Arg` reads by its declared column label. What must match is the constructor argument order when parameter names are not used to reorder them.

There is no need to add a no-arg constructor just for MyBatis to instantiate this class. The existing constructor is the instantiation contract used by the mapper.

## 4. Understanding the Attributes of @Arg

| Attribute | Role |
| --- | --- |
| `column` | Column or alias read from SQL results |
| `javaType` | Java type of the constructor parameter |
| `name` | Constructor parameter name for name-based mapping when appropriate metadata is available |
| `id` | Marks the parameter as part of the object's identity |
| `jdbcType` | Explicitly specifies the JDBC type when needed for data-handling rules |
| `typeHandler` | Explicitly specifies the handler converting JDBC values to Java types |
| `select` | Specifies a statement to load a related value or object |
| `resultMap` | References a result map for appropriate nested mapping needs |

`id = true` in `@Arg` does not declare a primary key for the table. Nor does it make SQL automatically deduplicate or return a single row. It marks an identifier component in result mapping, which matters for how MyBatis organizes related mappings.

`name` is not the column name. For instance, column `display_name` can feed a Java parameter named `displayName`:

```java
@Arg(
    name = "displayName",
    column = "display_name",
    javaType = String.class
)
```

The two names sit on opposite sides of the contract: `column` belongs to the SQL result, while `name` belongs to the Java constructor.

## 5. javaType Must Match the Actual Constructor

These two signatures are different:

```java
ProductSnapshot(Long id, String displayName, BigDecimal unitPrice)
```

```java
ProductSnapshot(long id, String displayName, BigDecimal unitPrice)
```

In Java annotations, the corresponding declarations also differ:

```java
@Arg(column = "id", javaType = Long.class)
```

```java
@Arg(column = "id", javaType = long.class)
```

MyBatis uses type information to resolve and invoke the constructor. Do not rely on Java's ability to box or unbox in a handwritten call to assume reflection will choose a constructor with a different type.

For instance, a mapping declaring `Long.class` when the class only has a constructor taking `long` can fail to find a matching constructor. This is an instantiation-signature error, distinct from SQL `NULL` failing to pass into a primitive.

Unlike XML mappers, `javaType` in `@Arg` accepts a Java class literal. Write `long.class` or `Long.class`, not XML alias strings like `_long`.

When a class has overloaded constructors, declaring the exact parameter types is even more important. When the goal is creating a specific business object, pick one clear instantiation constructor and keep the mapping synchronized with it.

## 6. Wrong Order Might Not Fail Immediately

If parameters have different types, wrong ordering usually prevents MyBatis from finding a constructor. But when multiple parameters share the same type, mapping can still run and produce corrupted data.

Example constructor:

```java
public PersonName(String firstName, String lastName) {
    this.firstName = firstName;
    this.lastName = lastName;
}
```

If `@Arg` entries are declared in the order `last_name`, `first_name`, both are still `String`. The constructor invokes normally, yet first and last names are swapped.

Therefore, a test asserting only "no exception thrown" is insufficient. Verify that every value lands in the exact intended component of the object.

With positional mapping, whenever constructor parameter order changes, update the mapping at the same time. Unchanged property names and getters will not protect a reordered argument list.

## 7. Name-Based Mapping with name

When you want `@Arg` declarations to be independent of annotation order, you can use constructor parameter names. The requirement is that MyBatis must know the actual parameter names.

Two common ways to supply names are:

1. Compile Java with the `-parameters` flag and use an appropriate `useActualParamName` setting.
2. Place MyBatis's `@Param` directly on constructor parameters.

Merely writing variable names in a `.java` source file does not guarantee those names are retained in bytecode the way MyBatis needs. This is an easy detail to miss when code works on a developer's machine but breaks after a build configuration change.

If `-parameters` is used for the original `ProductSnapshot` constructor, the mapping can be written in a different order while explicitly specifying all names:

```java
@ConstructorArgs({
    @Arg(name = "unitPrice", column = "unit_price",
         javaType = BigDecimal.class),
    @Arg(name = "id", id = true, column = "id",
         javaType = Long.class),
    @Arg(name = "displayName", column = "display_name",
         javaType = String.class)
})
```

MyBatis has the name metadata needed to align values with the constructor signature. Name the entire parameter set rather than mixing some named arguments with positional ones.

If choosing to annotate directly with `@Param`, replace the constructor signature in the class with the form below, adding `import org.apache.ibatis.annotations.Param`:

```java
public ProductSnapshot(
        @Param("id") Long id,
        @Param("displayName") String displayName,
        @Param("unitPrice") BigDecimal unitPrice) {
    this.id = Objects.requireNonNull(id, "id is required");
    this.displayName = Objects.requireNonNull(
            displayName, "displayName is required");
    this.unitPrice = Objects.requireNonNull(
            unitPrice, "unitPrice is required");

    if (displayName.isBlank()) {
        throw new IllegalArgumentException("displayName must not be blank");
    }
    if (unitPrice.signum() < 0) {
        throw new IllegalArgumentException("unitPrice must not be negative");
    }
}
```

This makes the Java model depend on a MyBatis annotation. If the project wants to keep domain models framework-independent, choose `-parameters` metadata or stay with positional mapping backed by clear tests.

`@Param` on mapper method parameters and `@Param` on constructor parameters serve two different points: the former names SQL input data, while the latter identifies initialization arguments for named constructor mapping.

## 8. SQL NULL and Constructor Validation Rules

Suppose SQL returns a row:

```text
id = 42
display_name = "Bàn phím"
unit_price = NULL
```

With the original mapper, the argument list becomes:

```text
[42L, "Bàn phím", null]
```

The `ProductSnapshot` constructor rejects the missing price. The query fails and the instantiation error may be wrapped in MyBatis or Spring integration exceptions. When diagnosing, inspect the inner cause to see which constraint was violated.

Do not remove constructor checks just to let the query pass. Decide the data semantics:

| Meaning of Missing Value | Appropriate Handling |
| --- | --- |
| Invalid data because products must have a price | Keep the error; fix data and write paths |
| Price not yet decided in draft stage | Use a read model or state type that represents an unset price |
| Business has a valid default | Normalize via SQL or a clearly defined conversion step |

`COALESCE(unit_price, 0)` only makes sense if a missing price is defined as zero price. If `NULL` means "no price yet", replacing it with `0` produces a type-valid object with false information.

`jdbcType` does not supply a default value. Nor does `callSettersOnNulls` affect constructors, because it relates to property assignment and cannot populate a required parameter with data.

Distinguish zero rows from a row containing `NULL`. For a mapper method returning a single object, zero rows normally produce `null` without calling the constructor. A row whose mapped values are all null can also be handled depending on `returnInstanceForEmptyRow` and the mapping path. Do not treat constructor checks as proof that every SQL row is always constructed and validated; product queries should return a genuinely non-null identifier as well.

## 9. Mapping Records

Records fit constructor mapping naturally because their components pass through the canonical constructor. Example using Java 17:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductRecord(
        Long id,
        String displayName,
        BigDecimal unitPrice) {

    public ProductRecord {
        Objects.requireNonNull(id, "id is required");
        Objects.requireNonNull(displayName, "displayName is required");
        Objects.requireNonNull(unitPrice, "unitPrice is required");
    }
}
```

The mapper can declare arguments explicitly in canonical constructor order:

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE id = #{id}
    """)
@ConstructorArgs({
    @Arg(id = true, column = "id", javaType = Long.class),
    @Arg(column = "display_name", javaType = String.class),
    @Arg(column = "unit_price", javaType = BigDecimal.class)
})
example.model.ProductRecord findRecordById(@Param("id") long id);
```

This method snippet can be placed in the mapper that already has the imports from the first example. The record's accessors are `id()`, `displayName()`, and `unitPrice()`; no JavaBean-style getters or setters are needed just for constructor mapping.

MyBatis also supports automatic constructor inference under appropriate configurations. When choosing explicit `@ConstructorArgs`, read the mapping by the exact columns and types declared rather than assuming auto-mapping will fix a mismatched signature.

## 10. Constructor with a Related Object

`@Arg` can receive an object loaded by another statement via `select`. Example using two records, each public record in its own Java file:

```java
package example.model;

public record CategorySnapshot(Long id, String name) {
}
```

```java
package example.model;

public record ProductWithCategory(
        Long id,
        String displayName,
        CategorySnapshot category) {
}
```

Mapper reading the category:

```java
package example.persistence;

import example.model.CategorySnapshot;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CategoryMapper {

    @Select("SELECT id, name FROM category WHERE id = #{id}")
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "name", javaType = String.class)
    })
    CategorySnapshot findById(@Param("id") long id);
}
```

In the product mapper:

```java
@Select("""
    SELECT id, display_name, category_id
    FROM product
    WHERE id = #{id}
    """)
@ConstructorArgs({
    @Arg(id = true, column = "id", javaType = Long.class),
    @Arg(column = "display_name", javaType = String.class),
    @Arg(
        column = "category_id",
        javaType = example.model.CategorySnapshot.class,
        select = "example.persistence.CategoryMapper.findById"
    )
})
example.model.ProductWithCategory findWithCategoryById(
        @Param("id") long id);
```

The `category_id` value feeds the category query; the returned `CategorySnapshot` becomes the third argument to `ProductWithCategory`'s constructor. Therefore, `javaType` on this `@Arg` is `CategorySnapshot.class`, not `Long.class` simply because the input column is a numeric key.

Both mappers must be registered in the same configuration. The example record permits `category` to be absent; if the business model forbids that, the constructor must validate it and the application must decide how to handle a missing relationship.

Nested selects can trigger extra queries per related key, especially when reading lists. Across many distinct keys, this design can lead to N+1 queries. Constructor mapping does not eliminate that cost; consider join projections, batch loading, or result maps appropriate for the target dataset.

## 11. TypeHandlers Still Run Before the Constructor Is Called

The constructor receives Java values after conversion from JDBC. When a column needs custom conversion rules, specify the handler on `@Arg`:

```java
@Arg(
    column = "status_code",
    javaType = ProductStatus.class,
    typeHandler = ProductStatusTypeHandler.class
)
```

This configuration snippet illustrates a case where the application defines `ProductStatus`, `ProductStatusTypeHandler`, and a constructor with a matching parameter. Those classes are not built-in MyBatis types.

The handler must preserve data semantics, including `NULL` and invalid codes. For example, if a handler reads SQL `NULL` via a primitive JDBC getter and returns `0` without checking `wasNull()`, the constructor only sees `0`. A `requireNonNull` check cannot detect missing information already lost in the conversion step.

Therefore, view the full pipeline:

```text
SQL projection
    -> JDBC value
    -> TypeHandler
    -> Constructor argument list
    -> Object validation invariants
```

Each stage must preserve information or convert according to an agreed rule, rather than making the constructor responsible for fixing distortions from earlier stages.

## 12. Registering and Using the Mapper

Annotations are processed by MyBatis when the mapper is registered. Register via `Configuration.addMapper(ProductMapper.class)` in plain MyBatis applications, or via mapper scanning in Spring integration.

Once a configured `SqlSessionFactory` is available, direct MyBatis calls look like:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductSnapshot product = mapper.findById(42L);

    if (product != null) {
        System.out.println(product.getDisplayName());
    }
}
```

In Spring, applications typically inject the mapper so the integration layer manages sessions and transactions. You do not manually implement the mapper or invoke constructors in place of MyBatis in data-access code.

A unit test calling `new ProductSnapshot(...)` tests the constructor but does not verify the mapping. To verify annotations, call the real mapper through SQL, JDBC, and object construction.

## 13. Common Errors and How to Check Them

| Symptom | Cause to Cross-Check |
| --- | --- |
| No matching constructor found | Count, order, or types of `@Arg` do not match signature |
| Named mapping fails to resolve constructor | Wrong `name`, missing name metadata, or name mismatches constructor `@Param` |
| Column read error | `column` absent from result or alias changed |
| Object created with swapped data | Same-type parameters mapped in wrong order |
| Constructor error wrapped in query exception | Data violates invariant such as `null`, blank string, or negative number |
| Relationship not loaded properly | Wrong `select` statement, wrong key column, related mapper unregistered |
| List reads slowly | Nested select issuing extra SQL queries |

When diagnosing, take the actual constructor signature as the reference point. Then build a table with position, name if used, column, Java type, and a sample value for each `@Arg`.

Example:

| Constructor Call Position | Column | Type | Actual Value |
| --- | --- | --- | --- |
| 1 | `id` | `Long` | `42L` |
| 2 | `display_name` | `String` | `"Bàn phím"` |
| 3 | `unit_price` | `BigDecimal` | `null` |

This table shows the constructor was resolved properly, while the price data violated an invariant. If that same table declared the first type as `Integer` while the constructor expected `Long`, fix the type mapping before investigating business validation.

## 14. Valuable Tests

A small integration test suite should cover:

1. A row with complete values, asserting each getter or record accessor receives the exact data.
2. Zero rows, confirming the absent-result contract.
3. A required value as SQL `NULL`, confirming the rejection policy or absent representation works.
4. Price equal to `0`, confirming it is not confused with a missing price.
5. Multiple parameters of the same type, confirming positions are not swapped.
6. If using `name`, running under the actual build configuration to confirm name metadata is present.
7. If using nested selects, verifying the related object and SQL count match design.

Do not assert only the number of returned objects. A constructor mapping mismatch between two `String` fields still returns the right row count without throwing an exception.

When testing data errors, assert that the root cause relates to the expected invariant, rather than coupling tests tightly to every exception wrapper layer of a specific integration version.

## 15. Keeping Mappings Synchronized with Models

Changing a constructor changes the instantiation contract, even if public getters or external JSON shapes remain unchanged. Whenever adding, removing, changing types, or reordering parameters, review all `@ConstructorArgs` targeting that class.

Use positional mapping when signatures are short and stable; use `name` when arguments need extra clarity and name metadata is under control. In both cases, declare exact types, keep invariants inside the constructor, and test through real mappers. That allows MyBatis to instantiate immutable objects without needing a post-construction mutation phase.