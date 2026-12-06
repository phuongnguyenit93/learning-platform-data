# Handling Multiple Constructors and Explicit Selection Configuration

## 1. The Problem When a Class Has Multiple Ways to Initialize

An immutable class can have multiple constructors to serve different needs: creating an object with minimal data, creating a complete object, or providing a convenient call path for application code. When MyBatis reads a SQL row into that object, the Mapper author needs to specify the initialization path that fits the queried data.

For example, a list query only selects customer ID and name, whereas a detail query also selects email. Having both queries return the `CustomerCard` class does not mean they must use the same constructor. Each query needs a clear contract between the fetched columns and the Java signature invoked.

This lesson uses two options: declaring an explicit `<constructor>` in `resultMap`, or selecting a constructor for automatic mapping with `@AutomapConstructor`. The two options have different scopes and should be evaluated per actual mapped statement executed.

## 2. Start from the Actual Java Signatures

Consider the following class:

```java
package example.customer;

import java.util.Objects;
import org.apache.ibatis.annotations.Param;

public final class CustomerCard {
    private final Long id;
    private final String name;
    private final String email;

    public CustomerCard(
            @Param("id") Long id,
            @Param("name") String name) {
        this(id, name, null);
    }

    public CustomerCard(
            @Param("id") Long id,
            @Param("name") String name,
            @Param("email") String email) {
        this.id = Objects.requireNonNull(id, "id");
        this.name = Objects.requireNonNull(name, "name");
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

The class has two signatures:

| Constructor | Data to supply | Meaning in the example |
| --- | --- | --- |
| `(Long, String)` | `id`, `name` | Minimal customer card; email not loaded |
| `(Long, String, String)` | `id`, `name`, `email` | Card with email info from query |

The two-argument constructor delegates to the three-argument constructor to reuse invariant checks. That does not turn two signatures into one. If MyBatis invokes the two-argument constructor, the call `this(id, name, null)` is Java behavior defined by the class.

In the example, `email == null` is permitted. For a domain model where email is required, do not create a shortened constructor like the one above merely to serve a query missing that column. In that case, a dedicated result class for the list view expresses the data more accurately.

## 3. Selecting a Constructor via Explicit resultMap

`<constructor>` allows describing each argument via `idArg` or `arg`. When using argument names, `name` must match the constructor name recognized by MyBatis; you can use `@Param` or names retained in bytecode with appropriate configuration. `javaType` clarifies the type to pass. [MyBatis documentation on constructor mapping](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

For the `CustomerCard` class, create two result maps:

```xml
<resultMap id="customerCardBrief"
           type="example.customer.CustomerCard"
           autoMapping="false">
  <constructor>
    <idArg name="id" column="customer_id"
           javaType="java.lang.Long"/>
    <arg name="name" column="customer_name"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>

<resultMap id="customerCardDetail"
           type="example.customer.CustomerCard"
           autoMapping="false">
  <constructor>
    <idArg name="id" column="customer_id"
           javaType="java.lang.Long"/>
    <arg name="name" column="customer_name"
         javaType="java.lang.String"/>
    <arg name="email" column="customer_email"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Two arguments `(Long, String)` identify the compact signature. Three arguments `(Long, String, String)` identify the full signature. Here there is no `constructor="brief"` attribute or Java method name to select; the set of arguments and their types themselves describe the call to make.

`autoMapping="false"` keeps the example using only the declared bindings, rather than automatically filling extra properties from unmapped columns. It does not disable the arguments inside `<constructor>`.

The queries reference their corresponding result maps:

```xml
<select id="findBrief" resultMap="customerCardBrief">
  SELECT id AS customer_id,
         name AS customer_name
  FROM customer
  WHERE id = #{id}
</select>

<select id="findDetail" resultMap="customerCardDetail">
  SELECT id AS customer_id,
         name AS customer_name,
         email AS customer_email
  FROM customer
  WHERE id = #{id}
</select>
```

Corresponding Mapper interface:

```java
package example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerCard findBrief(@Param("id") Long id);

    CustomerCard findDetail(@Param("id") Long id);
}
```

Suppose the source row is `id=41`, `name='Lan'`, `email='lan@example.test'`:

| Method | Signature receiving data from mapping | Email result |
| --- | --- | --- |
| `findBrief(41L)` | `(Long, String)` | `null`, as defined by the compact constructor |
| `findDetail(41L)` | `(Long, String, String)` | `"lan@example.test"` |

Distinguish an email that was not queried from an email that is actually `NULL` in the database. If the domain must distinguish the two states, use two separate result types or explicitly represent the load state; a single nullable field may not carry enough information.

## 4. Selecting a Constructor for Automatic Mapping

When using `resultType` and constructor auto-mapping, you can mark the intended constructor with `@AutomapConstructor`. This annotation is intended for selecting a constructor for automatic mapping. [AutomapConstructor Javadoc](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/AutomapConstructor.html).

Example of another result class with two constructors and no no-arg constructor:

```java
package example.customer;

import org.apache.ibatis.annotations.AutomapConstructor;
import org.apache.ibatis.annotations.Param;

public final class CustomerRow {
    private final Long id;
    private final String name;
    private final String email;

    public CustomerRow(Long id) {
        this(id, null, null);
    }

    @AutomapConstructor
    public CustomerRow(
            @Param("id") Long id,
            @Param("name") String name,
            @Param("email") String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

If choosing name-based auto-mapping on a MyBatis version supporting this setting, the configuration inside `<settings>` is:

```xml
<setting name="argNameBasedConstructorAutoMapping" value="true"/>
```

The `argNameBasedConstructorAutoMapping` setting has existed since MyBatis 3.5.10 and controls looking up columns by argument name in constructor auto-mapping. [MyBatis configuration documentation](https://mybatis.org/mybatis-3/configuration.html#settings).

The mapped statement can be:

```xml
<select id="findRow" resultType="example.customer.CustomerRow">
  SELECT email AS email,
         id AS id,
         name AS name
  FROM customer
  WHERE id = #{id}
</select>
```

The example intentionally reorders columns to demonstrate name-based intent. It needs to run in a configuration with name-based mapping enabled and available parameter names such as `@Param` above. Do not copy the query alone and assume it will also work properly with positional column auto-mapping.

Annotate only one constructor with `@AutomapConstructor`. In the automatic mapping branch, MyBatis reports an error when multiple constructors are annotated; when name-based mapping is enabled and a class has multiple constructors without one chosen, MyBatis also requires an explicit choice. If explicit constructor mapping is present, MyBatis processes that mapping first; the auto-mapping annotation does not replace the XML argument list. [Object-creation source in DefaultResultSetHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.html).

## 5. Do Not Fix the Wrong Selection Mechanism

Before adding annotations or editing settings, identify which approach the mapped statement is using:

| Configuration in use | Where selection is expressed | What to check |
| --- | --- | --- |
| `resultMap` with `<constructor>` | `idArg` and `arg` elements | Argument count, names, types, columns, and corresponding constructor |
| `resultType` relying on constructor auto-mapping | Annotated constructor and related settings | Single choice, column names or order, data types |
| Class has no-arg constructor and no explicit constructor mapping | May enter the no-arg instantiation path | Whether the object is being populated via properties/fields instead of the desired constructor |

Spring's `@Autowired` is not a constructor selection directive for MyBatis. Nor does a query result object created by MyBatis automatically become a Spring bean merely because its class carries Spring annotations.

Similarly, placing `@AutomapConstructor` on a three-argument constructor does not fix XML that declares two `arg` elements with wrong types. To inspect the explicit path, read the exact `resultMap`; to inspect the automatic path, read the constructors and the active auto-mapping settings.

Do not add a no-arg constructor and set immutable fields to default values just to make a mapping error go away. Such a change can switch the instantiation path and allow a state that the original class design rejected.

## 6. Common Errors When Overloads Exist

### Declaring Too Few or Too Many Arguments

If the class only retains the `(Long, String, String)` constructor while the mapping still describes `(Long, String)`, the contract is outdated. MyBatis does not infer that the missing email argument should be filled with `null` as the author intended.

In the `CustomerCard` example, email is set to `null` because a two-argument constructor actually exists and deliberately calls `this(id, name, null)`. That is behavior designed inside the class, not an XML argument-padding rule.

### Declaring Similar Types That Have Different Signatures

`Long` and `long`, `Integer` and `int` must be verified accurately. With XML, using fully qualified class names for wrappers makes the signature clear to read. If a constructor accepts a primitive, check the corresponding primitive alias and `SQL NULL` scenarios.

Two constructors like these are two distinct overloads:

```java
public CustomerToken(Long id, String label) { /* ... */ }
public CustomerToken(long id, String label) { /* ... */ }
```

Looking only at the value `41` in the database is not enough to conclude which overload is selected. The mapping must describe the desired Java type; at the same time, the design needs a clear reason to keep two nearly identical overloads.

### Relying on Constructor Position in Source Code

Putting the desired constructor at the top of the file is not a mapping contract. Declaration order in source code does not express the requirement that a list query must use the two-argument constructor and a detail query must use the three-argument constructor. Express that in the mapping or in the annotation serving the automatic mechanism.

### Confusing an Error Inside the Constructor with a Constructor Selection Error

The right constructor may have been selected yet rejected the data. In `CustomerCard`, a row with `name=NULL` will violate `Objects.requireNonNull(name, "name")`. In that situation, inspect the data and the root cause exception; changing overloads can hide an invariant violation that needs attention.

## 7. Designing Multiple Queries While Keeping Contracts Readable

A class shared by multiple queries needs a consistent data shape. If each query drops a different set of columns and calls a different overload, the number of object states can grow rapidly. Consumers of the class no longer know whether a `null` field comes from missing data, an unselected column, or a shortened constructor's default assignment.

Consider the following designs as needed:

- Use one full constructor and separate result maps for queries that truly share the same data shape.
- Use `CustomerListItem` and `CustomerDetail` when list and detail views have different contracts.
- Keep secondary constructors for application convenience while still declaring a clear constructor for receiving SQL data in the Mapper.
- Use a domain factory after the data-reading step if creating the domain object requires additional rules, services, or context beyond a single SQL row.

A static factory like `CustomerCard.fromDatabase(...)` is not invoked merely by naming it inside `<constructor>`. If you want a factory conversion step, express that step explicitly in application code or use an appropriate extension mechanism; do not treat a factory as a constructor overload.

## 8. Building Verification for the Selected Constructor

When preparing integration tests, verify values that reflect the contract of each query:

```java
CustomerCard brief = mapper.findBrief(41L);
CustomerCard detail = mapper.findDetail(41L);

// Illustrative assertions for the application's test suite:
assertEquals(Long.valueOf(41L), brief.getId());
assertEquals("Lan", brief.getName());
assertNull(brief.getEmail());

assertEquals(Long.valueOf(41L), detail.getId());
assertEquals("Lan", detail.getName());
assertEquals("lan@example.test", detail.getEmail());
```

Choose non-`null` email data when testing the detail query. If email in the test data is also `NULL`, looking only at `getEmail()` makes it hard to tell a correct detail mapping apart from a mistakenly used compact mapping.

When adding a new overload, review queries relying on automatic constructor selection. For explicit mappings, re-check the declared signature. For automatic mappings, check that the selection annotation is still in the right place and that name/column-order settings still fit.

Beyond normal values, choose scenarios meaningful to the class's invariants: nullable columns, invalid customer names, numeric boundary values, or a newly added field in the query. Verification checks should detect specific incorrect behavior rather than merely checking that the Mapper returns a non-`null` object.

## 9. Checklist When a Result Class Has Multiple Constructors

- List the signatures actually present in the running artifact.
- Determine whether the mapped statement uses explicit constructor mapping or automatic mapping.
- For `<constructor>`, declare complete columns, names where needed, and Java types for each argument.
- For automatic mapping, select a single appropriate constructor and confirm related settings.
- Reconcile `NULL` data against primitives, wrappers, and invariant checks in the class.
- Verify each list/detail query uses the right data contract.
- When adding an overload, do not rely on declaration order or IDE test runs alone to conclude that selection is unambiguous.
- If multiple overloads make object state hard to reason about, consider dedicated result classes for each data shape.
