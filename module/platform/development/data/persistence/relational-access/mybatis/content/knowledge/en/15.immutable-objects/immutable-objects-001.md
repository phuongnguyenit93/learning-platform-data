# Mapping via Constructor Instead of Setter

## 1. Why Choose a Constructor When Reading Data?

A `SELECT` statement returns columns, while a Java application needs a meaningful object. MyBatis bridges the two sides through result mapping. With a standard JavaBean, object creation can happen as follows:

```text
Create object using no-arg constructor
    → set id
    → set product code
    → set name
    → set price
    → return object to application
```

This approach fits when the model is designed to mutate property by property. However, a read model such as a product price snapshot typically needs all required data immediately upon creation. If calling `new ProductSnapshot()` and assigning fields gradually is allowed, the class can exist in a state missing a code, missing a price, or lacking an established identifier.

Constructor mapping turns values from SQL results into constructor arguments:

```text
SQL result row
    → extract declared columns
    → convert to corresponding Java types
    → invoke constructor with all arguments
    → return initialized object
```

In the MyBatis module, this preserves the developer's control over writing SQL. What changes is how MyBatis instantiates the object receiving the result. The Mapper still declares the query; `resultMap` describes the columns passed into the constructor; `TypeHandler` performs data conversion when needed.

After this lesson, you will be able to:

- Identify when to use constructor mapping for an immutable read model.
- Create a setterless class and map it with an explicit `resultMap`.
- Distinguish the responsibilities of SQL, mapping, and the constructor.
- Handle basic risks related to data types, argument ordering, and `NULL` values.

## 2. What Problem Does Constructor Mapping Solve?

Consider a mutable model:

```java
public class ProductRow {
    private Long id;
    private String sku;

    public ProductRow() {
    }

    public void setId(Long id) {
        this.id = id;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }
}
```

Application code can instantiate `ProductRow` without having assigned `id` and `sku`. Depending on the design, that state may be valid or may cause errors to surface very far from the time the data was read.

With an immutable class, the constructor establishes the required data right from the start:

```java
public ProductSnapshot(Long id, String sku, String name, BigDecimal price) {
    // Validate data and assign all state here.
}
```

When mapping through this constructor, MyBatis must have the corresponding values to invoke it. The rules validated by the constructor are also enforced when the object is created from a query result.

However, calling a constructor is not enough by itself to make a class immutable. A constructor can still belong to a class containing setters, public fields, or references to mutable collections. Immutability is a design characteristic of the Java class; constructor mapping is the mechanism that enables MyBatis to instantiate that class properly.

| Aspect | Setter-based model | Constructor-initialized model |
| --- | --- | --- |
| Initial state | Can be populated gradually | Has arguments right at creation time |
| Required data validation | May be scattered or in a separate step | Can be centralized in the constructor |
| Mutation after creation | Depends on update methods | Can be proactively prevented by class design |
| Mapping contract | Property names and assignability | Constructor, types, and columns as arguments |
| Common use cases | Update DTOs, intermediate data | Read models, domain values, report results |

There is no need to convert every class to be immutable. Choose based on the data lifecycle and how the application uses it.

## 3. Example: Product Data Snapshot

Suppose the application has the table:

```sql
CREATE TABLE product (
    id          BIGINT         PRIMARY KEY,
    sku         VARCHAR(40)    NOT NULL,
    name        VARCHAR(200)   NOT NULL,
    price       DECIMAL(12, 2) NOT NULL
);
```

An example row:

```sql
INSERT INTO product (id, sku, name, price)
VALUES (101, 'BOOK-JAVA-01', 'Practical Java', 250000.00);
```

The application wants to read this data into `ProductSnapshot`. The name `Snapshot` emphasizes that this is a value at the time of the query. When the database changes afterward, the Java object held in memory does not automatically update.

### 3.1. Java Class Design

The following example uses Java 17 and places the class in the `example.mybatis.readmodel` package:

```java
package example.mybatis.readmodel;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductSnapshot {
    private final Long id;
    private final String sku;
    private final String name;
    private final BigDecimal price;

    public ProductSnapshot(
            Long id,
            String sku,
            String name,
            BigDecimal price) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.sku = requireText(sku, "sku");
        this.name = requireText(name, "name");
        this.price = Objects.requireNonNull(price, "price is required");

        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must be non-negative");
        }
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

The class has one public constructor, `private final` fields, and getter methods. The stored types in the example are `Long`, `String`, and `BigDecimal`, all of which are immutable types. There is no setter to modify `price` on an object that has already been read.

The checks in the constructor reflect the contract of this model: it must have an identifier, SKU, name, and non-negative price. Another reporting model might allow name or price to be absent; in that case, design the corresponding contract instead of copying these checks verbatim.

### 3.2. Mapper Declaration

```java
package example.mybatis.mapper;

import example.mybatis.readmodel.ProductSnapshot;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductSnapshot findById(@Param("id") Long id);
}
```

`@Param("id")` names the parameter for the SQL statement. It serves the path of passing data into the query. Constructor arguments receive data on the result-reading path and are declared separately in `resultMap`.

### 3.3. Constructor Mapping in XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.mybatis.mapper.ProductMapper">
    <resultMap id="productSnapshotMap"
               type="example.mybatis.readmodel.ProductSnapshot"
               autoMapping="false">
        <constructor>
            <idArg column="product_id" javaType="java.lang.Long"/>
            <arg column="product_sku" javaType="java.lang.String"/>
            <arg column="product_name" javaType="java.lang.String"/>
            <arg column="product_price" javaType="java.math.BigDecimal"/>
        </constructor>
    </resultMap>

    <select id="findById" resultMap="productSnapshotMap">
        SELECT id    AS product_id,
               sku   AS product_sku,
               name  AS product_name,
               price AS product_price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

In this configuration:

- `type` specifies the Java class to instantiate.
- `<constructor>` describes how to instantiate the object via its constructor.
- `<idArg>` declares the argument used as the identifier in MyBatis's result mapping mechanism.
- `<arg>` declares the remaining constructor arguments.
- `column` points to the column label in the query result, here the `product_*` aliases.
- `javaType` specifies the Java type of the argument.
- `autoMapping="false"` keeps the example's result mapping explicit.

The example uses positional mapping. The order of the four elements inside `<constructor>` matches the `(Long id, String sku, String name, BigDecimal price)` order of the constructor. When multiple arguments share the `String` type, swapping `sku` and `name` may still match by type while breaking data semantics. Therefore, order and semantics must be verified together.

`<idArg>` does not mean asking the database to generate a key and does not automatically enable `useGeneratedKeys`. It is a declaration for the result-reading path. When choosing types for arguments, using fully qualified class names as above clearly distinguishes `java.lang.Long` from primitive `long`.

## 4. How Does a SQL Row Become an Object?

For the product row `id = 101`, the flow can be visualized via the data-equivalent Java call:

```java
ProductSnapshot product = new ProductSnapshot(
    101L,
    "BOOK-JAVA-01",
    "Practical Java",
    new BigDecimal("250000.00")
);
```

MyBatis reads the declared columns, uses the appropriate type-handling mechanism to extract values from JDBC, and instantiates the object with the matching constructor. The snippet above illustrates the input data; the application does not need to write that call in the Mapper.

Three parties have distinct responsibilities:

| Component | Responsibility in the example |
| --- | --- |
| SQL | Select the right row and output the right columns and aliases to map |
| `resultMap` | Connect result columns to each argument and Java type |
| Constructor | Establish object state and enforce the class contract |

For instance, the constructor checks `price >= 0`, but cannot know on its own whether the SQL query selected the wrong product. Conversely, SQL returning all columns does not guarantee a valid Java object if the constructor receives the wrong values due to misordered configuration.

The application can read the object using a standalone `SqlSession` configured with the Mapper:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductSnapshot product = mapper.findById(101L);

    if (product != null) {
        System.out.println(product.getSku());
        System.out.println(product.getPrice());
    }
}
```

This snippet assumes an existing `SqlSessionFactory sqlSessionFactory` and an import of `org.apache.ibatis.session.SqlSession`. In a Mapper method returning a single object as above, finding no row yields `null`. The created object retains its values after the session closes; using an immutable type does not turn `SqlSession` into a component that can be shared arbitrarily across threads.

## 5. Why Choose Explicit Mapping in This Example?

MyBatis is capable of auto-mapping constructors under the right conditions and settings. When building an important read model, an explicit `resultMap` makes the contract between SQL and Java directly visible:

```text
product_id    → Long       → 1st argument
product_sku   → String     → 2nd argument
product_name  → String     → 3rd argument
product_price → BigDecimal → 4th argument
```

Adding another column to `SELECT` does not add an argument to the declared constructor. Renaming a Java field does not automatically fix a SQL alias either. When changing the model, both the constructor and the `resultMap` must be reviewed.

Constructor mapping can also use argument names with appropriate configuration and parameter name information. That is an option to reduce positional dependency, but it requires careful management of names and compiler settings. This lesson uses a single constructor and explicit ordering to clarify the fundamental mechanism.

## 6. `NULL`, Data Types, and Invalid Data

### 6.1. Absent Values Must Be Meaningful in the Model

A `NOT NULL` column on a base table can still become `NULL` in the result of a `LEFT JOIN` or a SQL expression. The mapping contract must be based on the actual query result.

If a value can be absent, consider an appropriate reference type such as `Long`, `Integer`, or a value type with a clear convention. Primitive arguments such as `long` cannot represent `null`. Do not blindly replace every `NULL` with `0` just to invoke the constructor, as doing so can change the meaning of the data.

In the `ProductSnapshot` example, price is required. When the result has `product_price = NULL`, the constructor refuses to create an object lacking a price. If the domain genuinely allows an undetermined price, use a model that permits that state and handle it explicitly on the application side.

### 6.2. Choose Java Types Matching Both Constructor and JDBC Data

JDBC values must be converted into the exact argument types. In the example above, `DECIMAL` is received as `BigDecimal`, and the `BIGINT` identifier is received as `Long`. For enums, domain codes, or special formats, an appropriate `TypeHandler` may be needed.

If you change the constructor from `Long` to `long`, or from `BigDecimal` to a `Money` class, the change is not confined to the class body. The argument declarations and data conversion path must be updated accordingly.

### 6.3. A Constructor Rejecting Data Causes the Read Operation to Fail

If the constructor throws an exception because data violates its contract, the mapping operation cannot produce a successful result. When diagnosing the error, inspect the exception cause chain, the validation message in the constructor, and the actual data of the failing row.

Do not add an empty constructor or setters just to make the error disappear. First identify the root cause:

1. The SQL query outputs the wrong column or wrong alias.
2. The argument configuration has the wrong order or type.
3. Stored data violates a rule expected by the model.
4. The model's rule is stricter than the actual domain requirement.

The fix depends on the cause. For example, report data retrieved from a `LEFT JOIN` might need a projection that allows missing information, rather than directly using a domain object that requires complete data.

## 7. What Limitations Does Immutability Have?

### 7.1. `final` Does Not Automatically Protect Collection Contents

The following only prevents reassigning the reference:

```java
private final List<String> tags;
```

If the constructor directly retains an `ArrayList` passed in by the caller, the caller can still mutate that list. A common design approach is to make an appropriate copy and expose only unmodifiable data:

```java
this.tags = List.copyOf(tags);
```

However, `List.copyOf` also has its own contract, such as rejecting `null` elements, and does not automatically make mutable elements immutable. When a model has collections or child object relationships, you must additionally design how that structure is built. Constructor mapping of a few simple columns does not yet solve the entire one-to-many result problem.

### 7.2. An Immutable Read Object Can Still Become Stale Data

Immutability means the object's state cannot be changed after creation by class design. It does not guarantee the data is always fresh relative to the database. Transactions, MyBatis caches, and query timing still determine which version of the data the application observes.

If a product's price changes, the application can read a new `ProductSnapshot`. For updating data, use a separate update statement or input model instead of adding setters to the snapshot merely to serve write operations.

### 7.3. Getters Can Be Used on the Parameter Write Path

An object without setters can still supply data to SQL through readable properties. For instance, `#{sku}` can retrieve its value from a parameter object's getter. The immutable design of a result object and the parameter design for an `INSERT` or `UPDATE` statement are two related decisions that should be evaluated according to specific needs.

## 8. Common Errors and What to Check

| Symptom | What to compare |
| --- | --- |
| MyBatis cannot instantiate the object | Does the constructor match the declared argument types? |
| `sku` and `name` are swapped | Does the order of `<arg>` elements of type `String` match the constructor semantics? |
| Argument receives missing value | Does the SQL alias match the `column` in the mapping? |
| Error when reading a row with `NULL` | Do the argument type and constructor checks allow absent values? |
| Error appears after adding a new constructor | Is constructor selection still unambiguous with the current configuration? |
| A field is not initialized as expected | Does that field have a corresponding argument or appropriate mapping mechanism? |
| Object has `final` fields yet its contents change | Is a reference to mutable data being retained or returned? |

With the current example, start from the trio: the `SELECT` column list, the four arguments in `<constructor>`, and the Java constructor signature. Comparing each position helps quickly catch configuration mistakes before examining more complex mechanisms.

## 9. Design Self-Check

Before using constructor mapping for a read model, answer:

- Is every required value present right at object creation time?
- Does `resultMap` explicitly specify the column, type, and corresponding argument order?
- Is there any risk of swapping semantics between two arguments of the same type?
- Which values can be `NULL` after a JOIN or SQL expression?
- Which rules does the constructor check, and what will the read operation do when data fails them?
- Are references stored in the class truly safe from external mutation?
- Does the application distinguish a read data snapshot from the current state in the database?

A short hands-on exercise is to read a product row with `ProductMapper`, inspect the getters, and compare them against the SQL values. Then try swapping the order of the two `String` `<arg>` elements in a practice environment to observe why matching types alone does not guarantee matching semantics. Restore the correct mapping before using the model in an application.

Constructor mapping makes the object creation contract explicit in MyBatis configuration. When the constructor, Java types, and SQL results are consistent, the application receives a fully initialized model that can remain immutable by class design.
