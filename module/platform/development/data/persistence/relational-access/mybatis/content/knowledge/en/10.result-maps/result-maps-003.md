# Declaring column, property, javaType, and jdbcType

A result mapping needs to state two things clearly: where a value moves from and to, and what type is used to read it. In MyBatis, `column` and `property` describe the source–target pair; `javaType` and `jdbcType` participate in describing data types and selecting the `TypeHandler`.

In the **resultMap** chapter of MYBATIS, understanding these four attributes properly helps Java applications write SQL explicitly while keeping parameter and result mapping consistent. A correct column name does not guarantee the right data type; a correct Java type cannot fix reading the wrong column.

This lesson uses a flat invoice object. The SQL examples can be practiced on PostgreSQL with a driver supporting `LocalDate`. JDBC types are declared using MyBatis `JdbcType` names, not arbitrary vendor-specific SQL type names.

## 1. Reading a mapping by two pairs of information

```xml
<result property="total"
        column="total_amount"
        javaType="java.math.BigDecimal"
        jdbcType="NUMERIC"/>
```

Can be read as:

```text
Result column total_amount
    → read via the appropriate type mechanism
    → becomes Java BigDecimal value
    → assigned to the total property of the target object
```

| Attribute | Question it answers | Example |
|---|---|---|
| `column` | Which result column is the value read from? | `total_amount` |
| `property` | Which property receives the value? | `total` |
| `javaType` | What is the Java type of the target value? | `java.math.BigDecimal` |
| `jdbcType` | Which JDBC type is described for the mapping? | `NUMERIC` |

Do not use `column` to name a Java property, nor use `property` to refer to a physical column name arbitrarily. Both sides may happen to share a name, but they have distinct roles.

## 2. Schema and target class for the example

### 2.1. The invoice table

```sql
CREATE TABLE invoice (
    invoice_id BIGINT PRIMARY KEY,
    buyer_label VARCHAR(150) NOT NULL,
    total_amount NUMERIC(19, 4) NOT NULL,
    due_date DATE,
    is_paid BOOLEAN
);

INSERT INTO invoice (
    invoice_id, buyer_label, total_amount, due_date, is_paid
)
VALUES (
    501, 'Công ty Minh An', 1250000.2500,
    DATE '2026-12-15', FALSE
);

INSERT INTO invoice (
    invoice_id, buyer_label, total_amount, due_date, is_paid
)
VALUES (
    502, 'Cửa hàng Bình Minh', 900000.0000,
    NULL, NULL
);
```

### 2.2. The InvoiceView class

```java
package example.invoices;

import java.math.BigDecimal;
import java.time.LocalDate;

public class InvoiceView {
    private Long id;
    private String customerName;
    private BigDecimal total;
    private LocalDate dueDate;
    private Boolean paid;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }

    public LocalDate getDueDate() {
        return dueDate;
    }

    public void setDueDate(LocalDate dueDate) {
        this.dueDate = dueDate;
    }

    public Boolean getPaid() {
        return paid;
    }

    public void setPaid(Boolean paid) {
        this.paid = paid;
    }
}
```

`Long` and `Boolean` are reference types. `BigDecimal` suits exact decimal currency amounts. `LocalDate` represents a due date without time or time zone.

The properties do not attempt to mirror the exact SQL column names. The `resultMap` will describe the specific relationship between the two sides.

## 3. resultMap declaring all four attributes

Interface:

```java
package example.invoices;

import java.util.Map;
import org.apache.ibatis.annotations.Param;

public interface InvoiceMapper {
    InvoiceView findById(@Param("id") Long id);

    Map<String, Object> findAsMap(@Param("id") Long id);
}
```

Mapping for the bean:

```xml
<resultMap id="invoiceViewMap"
           type="example.invoices.InvoiceView"
           autoMapping="false">
    <id property="id"
        column="invoice_id"
        javaType="java.lang.Long"
        jdbcType="BIGINT"/>

    <result property="customerName"
            column="buyer_label"
            javaType="java.lang.String"
            jdbcType="VARCHAR"/>

    <result property="total"
            column="total_amount"
            javaType="java.math.BigDecimal"
            jdbcType="NUMERIC"/>

    <result property="dueDate"
            column="due_date"
            javaType="java.time.LocalDate"
            jdbcType="DATE"/>

    <result property="paid"
            column="is_paid"
            javaType="java.lang.Boolean"
            jdbcType="BOOLEAN"/>
</resultMap>
```

Statement using it:

```xml
<select id="findById" resultMap="invoiceViewMap">
    SELECT invoice_id, buyer_label, total_amount, due_date, is_paid
    FROM invoice
    WHERE invoice_id = #{id}
</select>
```

The XML declarations in this lesson are placed inside:

```xml
<mapper namespace="example.invoices.InvoiceMapper">
    <!-- Place resultMaps and mapped statements here. -->
</mapper>
```

The example declares everything explicitly to show each attribute's role. In many simple beans, `javaType` and `jdbcType` can be omitted when MyBatis already infers and selects the right handler from available metadata. Declaring more attributes does not automatically make a mapping more accurate if the declared values are wrong.

## 4. column: the source is a column of the query result

### 4.1. The result column does not have to match the physical name

Under the standard configuration `useColumnLabel=true`, MyBatis reads by the column label provided by JDBC. For example:

```sql
SELECT total_amount AS payable_total
FROM invoice;
```

The label to use in the mapping is:

```xml
<result property="total"
        column="payable_total"
        javaType="java.math.BigDecimal"/>
```

`total_amount` remains the source column in the table, but `payable_total` is the name in the result set. Changing an alias without reviewing `column` can prevent the property from being populated properly.

If the application changes `useColumnLabel`, recheck how the driver supplies column names and labels. Do not assume all environments keep the same setting.

### 4.2. Expressions also need clear labels

```sql
SELECT SUM(total_amount) AS total_amount
FROM invoice;
```

The result can be mapped to a `total` property via the `total_amount` label, even though it is an aggregated value rather than an original table cell.

Therefore, identical column names alone do not guarantee identical business semantics. A mapping used for a specific invoice should not be arbitrarily reused for a summary report just because they share a label.

### 4.3. Joins need unambiguous labels

If a join selects two columns both labeled `id`, reading by label may not pick the intended value. Choose aliases like `invoice_id` and `customer_id`, then declare them appropriately for each property or child object.

`column` is not a SQL expression that will be re-evaluated. Writing `column="i.total_amount"` does not make MyBatis query table alias `i` again; the name must match the column metadata actually present in the result.

## 5. property: the target in the Java model

### 5.1. Property name, not column name

```xml
<result property="customerName" column="buyer_label"/>
```

`customerName` is the Java property. In this lesson's bean, it is represented by the field of the same name and the `setCustomerName` method.

Do not write:

```xml
<!-- Wrong for the example InvoiceView class. -->
<result property="buyer_label" column="buyer_label"/>
```

just because using the same string on both sides looks convenient. The Java class has no `buyer_label` property under the declared contract.

MyBatis supports reflection and multiple object-access mechanisms, but a bean with clear getters and setters makes data-assignment relationships easy to inspect. For immutable models or special constructors, use the corresponding mapping mechanism.

### 5.2. property can be a path

In another model, if an object has the structure:

```text
InvoiceWithCustomer
    customer
        name
```

a path such as `customer.name` can describe a nested target. When used, intermediate objects and their instantiation and assignment capabilities must be compatible.

Do not assume an arbitrary path works on every class. For a relationship that needs an identifier, an existence condition, or reusable child configuration, `association` is usually the construct to consider explicitly.

### 5.3. With Map, property is the target entry key

When the target type is a map, `property="total"` specifies the map key instead of a `setTotal` setter. That makes `javaType` more useful if you want to specify the type of each entry.

## 6. javaType: Java type of the mapped value

### 6.1. Different from resultMap type

```xml
<resultMap type="example.invoices.InvoiceView" ...>
```

`type` describes **the whole target object**.

```xml
<result javaType="java.math.BigDecimal" .../>
```

`javaType` describes **the value of a single property**.

Do not use `javaType="example.invoices.InvoiceView"` on the `total` property. Nor should you change the resultMap's `type` to `BigDecimal` just because one monetary field uses that type.

### 6.2. When can javaType be omitted?

For a bean with known property types, MyBatis can usually infer:

```xml
<result property="total" column="total_amount"/>
```

from `InvoiceView.total` being `BigDecimal`.

Similarly, `dueDate` as `LocalDate` and `paid` as `Boolean` are already defined on the Java class. Explicit declaration helps clarify intent or handle special cases, but is not mandatory simply because a property is not a `String`.

### 6.3. javaType must match the receiver

If the setter expects `BigDecimal` while the mapping declares an incompatible type, the handler may return a value that cannot be assigned. Do not use this attribute to force an arbitrary object into an incompatible setter.

Nor does it fix value ranges. Choosing `Long` does not keep an oversized numeric column within 64-bit bounds; choosing `BigDecimal` does not recover precision already lost earlier when data was stored in an approximate numeric type.

### 6.4. Full names and aliases

MyBatis provides Java type aliases. This lesson uses full names to avoid confusion.

One point to remember is that MyBatis primitive and wrapper type aliases follow specific rules. For example, `long` is an alias for `java.lang.Long`, whereas `_long` denotes the primitive `long` type. Unless you deliberately leverage aliases, writing full names makes nullability intent easier to read.

Setting `javaType="java.lang.Long"` cannot turn a Java property declared as a primitive into one capable of holding NULL. Class design still governs data-representation capability.

## 7. Map with explicitly declared entry types

If returning an invoice row as a map, you can declare:

```xml
<resultMap id="invoiceMapRow"
           type="java.util.HashMap"
           autoMapping="false">
    <id property="id"
        column="invoice_id"
        javaType="java.lang.Long"
        jdbcType="BIGINT"/>

    <result property="customerName"
            column="buyer_label"
            javaType="java.lang.String"
            jdbcType="VARCHAR"/>

    <result property="total"
            column="total_amount"
            javaType="java.math.BigDecimal"
            jdbcType="NUMERIC"/>

    <result property="dueDate"
            column="due_date"
            javaType="java.time.LocalDate"
            jdbcType="DATE"/>

    <result property="paid"
            column="is_paid"
            javaType="java.lang.Boolean"
            jdbcType="BOOLEAN"/>
</resultMap>

<select id="findAsMap" resultMap="invoiceMapRow">
    SELECT invoice_id, buyer_label, total_amount, due_date, is_paid
    FROM invoice
    WHERE invoice_id = #{id}
</select>
```

`Map<String, Object>` in the interface does not give MyBatis a typed setter for the `"total"` key. Declaring `javaType` makes clear that the value should be read as `BigDecimal`; likewise, `dueDate` is read as `LocalDate`.

This is a map representing one row. It is not an outer map keyed by `invoice_id` indexing multiple rows; that case requires a different contract such as an appropriate `@MapKey`.

For NULL values, whether an entry is present also depends on settings such as `callSettersOnNulls`. Declaring `javaType` does not automatically guarantee that the map always contains every key with a NULL value.

## 8. jdbcType: JDBC type, not a schema-changing command

### 8.1. Use JdbcType names

Examples of common values:

| SQL data | Typical JDBC name | Illustrative Java type |
|---|---|---|
| Large integer | `BIGINT` | `Long` |
| Character string | `VARCHAR` | `String` |
| Exact decimal | `NUMERIC` or `DECIMAL` depending on actual type | `BigDecimal` |
| Date | `DATE` | `LocalDate` |
| Boolean | `BOOLEAN` or environment equivalent | `Boolean` |
| Binary data | `BINARY`, `VARBINARY`, or appropriate LOB mechanism | `byte[]` or appropriate resource model |

Do not enter full vendor syntax like `NUMERIC(19,4)` or `VARCHAR(150)` into `jdbcType`. Precision, scale, and length belong to the schema; `jdbcType` accepts a JDBC type name.

Likewise, a vendor-specific type name like `BYTEA` is not automatically a `JdbcType` constant. Check how the driver represents that data type.

### 8.2. jdbcType participates in selecting type handling

MyBatis uses Java type, JDBC type, and handler registrations to determine how to read a value. In many standard bean mappings, `jdbcType` does not need to be declared on every column because built-in resolution already picks the right handler.

When custom handlers exist or multiple handlers apply to the same Java type, JDBC type metadata can matter. Check the actual handler registrations in use rather than adding a value just for appearance.

### 8.3. What jdbcType does NOT do

Declaring `jdbcType="NUMERIC"` does not:

- Change the column type in the database.
- Run a `CAST` expression on behalf of SQL.
- Enforce precision or scale on monetary values.
- Turn a formatted string like `"1.250.000 đồng"` into a number under locale rules.
- Add `NOT NULL` constraints or default values.

If SQL needs to cast an expression, design the conversion in SQL or an appropriate converter. If business logic requires rounding, define that rule separately.

## 9. NULL in results and NULL in parameters are two different directions

In a resultMap:

```xml
<result property="dueDate"
        column="due_date"
        javaType="java.time.LocalDate"
        jdbcType="DATE"/>
```

describes the **result-reading direction**.

In an insert or update statement:

```xml
#{dueDate,jdbcType=DATE}
```

describes the **parameter-binding direction**. When a Java value is NULL, the driver may need to know the JDBC type to bind NULL properly.

Declaring `jdbcType` in a resultMap does not automatically carry over to placeholders of the same name in a write statement. Identical property names do not create an automatic two-way configuration link.

### NULL is not replaced solely by type declarations

For invoice `502`, `due_date` and `is_paid` are NULL. `LocalDate` and `Boolean` can represent that state.

If primitive `boolean` is used instead of `Boolean`, a third state cannot be preserved merely by setting `javaType` in XML. The Java default value could be confused with an actual `FALSE` value.

Note also that `callSettersOnNulls` is off by default in typical configurations. A setter is not necessarily invoked for NULL; if the class has custom initializers, evaluate their impact. That is a null-setting policy, not a `column` error when the column already matches.

## 10. TypeHandler is where conversion happens

You can think of the four attributes as providing part of the contract for the read pipeline:

```text
column identifies the source
javaType and jdbcType assist in selecting how to read
TypeHandler produces the Java value
property identifies the assignment target
```

For standard types in this example, built-in handlers are usually sufficient. A custom handler is appropriate when rules require things such as:

- A status code in a `VARCHAR` column mapped to an enum via a custom code table.
- An integer in the database representing a different unit than the Java object.
- A driver-specific data type needing special read and write handling.

Do not simply change `javaType` to an enum and assume any business code in the column will be understood automatically. Define how the handler translates codes, handles NULL, and reports unknown values.

A broadly registered handler can affect multiple mappers. When behavior belongs to a single column, consider local declaration via `typeHandler` to keep scope clear.

## 11. Observing results at the mapper call site

The following code assumes `SqlSessionFactory sqlSessionFactory` is configured, the XML is registered, and both resultMaps above are placed in the `InvoiceMapper` namespace:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    InvoiceMapper mapper = session.getMapper(InvoiceMapper.class);

    InvoiceView invoice = mapper.findById(501L);
    java.util.Map<String, Object> row = mapper.findAsMap(501L);

    if (invoice == null || row == null) {
        throw new IllegalStateException("Sample invoice not found");
    }

    System.out.println(invoice.getCustomerName());
    System.out.println(invoice.getTotal().getClass().getName());
    System.out.println(row.get("total").getClass().getName());
    System.out.println(row.get("dueDate").getClass().getName());
}
```

With the sample data and declared mappings, `total` is read as `BigDecimal` and `dueDate` as `LocalDate`. Verify both **values** and **types**, not just that the mapper throws no exceptions.

For decimal numbers, choose the appropriate comparison criterion: `BigDecimal.equals` also checks scale, whereas `compareTo` compares numeric magnitude. Declaring the right type does not decide which comparison rule business logic requires.

## 12. Diagnosing by problem layer

| Symptom | What to check first |
|---|---|
| A property has no data | Does SQL select the column, does the alias match `column`, is `property` correct |
| A value goes into the wrong field | Duplicate column labels, swapped source–target mapping, or missing distinct aliases |
| Error assigning value to bean | Are `javaType`, property type, and handler return value compatible |
| Expected handler is not selected | Declared Java/JDBC types and handler registration scope |
| NULL fails on insert | Placeholder `jdbcType` and driver capability, not just the resultMap |
| Monetary value loses precision | Column type, SQL expression, value source, and conversion logic, not just mapping names |
| Map receives a different type than expected | Are entry types declared or is it relying entirely on JDBC metadata |
| XML rejects JDBC type name | Is the value a valid `JdbcType` name rather than a SQL type with length |

Do not fix a column-label error by changing `javaType`. Do not fix a business conversion error by renaming `property`. Identifying the right problem layer keeps mapper edits targeted.

## 13. Practice exercises

Using the data and mapper in this lesson:

1. Read invoice `501` as a bean and as a map; compare both values and types of `total`, `dueDate`, and `paid`.
2. Remove `javaType` from the standard bean mappings and explain what information in the Java class allows type inference.
3. Read invoice `502` and distinguish a NULL column from a missing-alias error.
4. Change `total_amount AS payable_total` in a query, update `column` accordingly, and verify the result.
5. Explain why `jdbcType="NUMERIC(19,4)"` is not how precision and scale are declared in a resultMap.
6. Design a status field with custom codes and indicate which part belongs to `column`/`property` and which belongs to `TypeHandler` rules.

A clear mapping must answer: which source column, which target property, which Java type, and which JDBC reading mechanism applies. When special conversion is needed, specify the rule in a handler or SQL instead of overloading these four attributes with responsibilities they do not perform.
