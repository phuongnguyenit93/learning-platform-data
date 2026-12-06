# Declaring resultMap and Reusing It by Identifier

An application often has multiple queries that return the same Java structure: finding a customer by ID, listing active customers, and reading all customers for an internal job. The SQL conditions differ, but the relationship between result columns and Java properties can be identical.

In the **resultMap** chapter of MYBATIS, the way to express that relationship is to declare a `resultMap` with an identifier and have mapped statements reference it. The application still writes SQL explicitly; MyBatis uses the selected configuration to convert JDBC data into Java objects consistently.

This lesson builds a complete flat mapping, reuses it within the same namespace, and references it from another namespace. Topics such as nested relationships or constructor mapping can be added to a resultMap, but the focus here is on identifiers, scope, and shared contracts.

## 1. What does a resultMap describe?

A simple declaration:

```xml
<resultMap id="customerSummaryMap"
           type="example.customers.CustomerSummary"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>
</resultMap>
```

describes:

- The name used to reference the configuration is `customerSummaryMap` in the current namespace.
- The target object type is `CustomerSummary`.
- The result column `customer_id` is assigned to the `id` property.
- The result column `customer_name` is assigned to the `name` property.
- Other properties are not automatically filled by convention in this mapping.

It does not contain query conditions, does not execute `SELECT` by itself, does not generate keys, and does not create table constraints. A SQL statement only uses this mapping when configured to reference it.

```text
Mapped statement
    → executes SQL
    → receives JDBC result set
    → looks up resultMap by identifier
    → maps columns to target object
```

In practice, MyBatis prepares the configuration before processing results; the diagram above represents data roles and does not require the application to perform each step manually.

## 2. Distinguishing different kinds of names in a mapper

Consider the structure:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerSummaryMap"
               type="example.customers.CustomerSummary">
        <id property="id" column="customer_id"/>
    </resultMap>

    <select id="findById" resultMap="customerSummaryMap">
        SELECT customer_id FROM customer WHERE customer_id = #{id}
    </select>
</mapper>
```

Each name has its own role:

| Component | Meaning |
|---|---|
| `namespace="example.customers.CustomerMapper"` | Identifier namespace of the mapper |
| `resultMap id="customerSummaryMap"` | Name of the result mapping configuration |
| `select id="findById"` | Mapped statement name, usually matching a mapper method |
| `resultMap="customerSummaryMap"` on select | Reference from the statement to the result configuration |
| `property="id"` | Property of the Java object |
| `column="customer_id"` | Column or column label in the JDBC result according to metadata reading configuration |
| `#{id}` | Java parameter value passed into the SQL condition |

In particular, the `id` attribute on `<resultMap>` is different from the `<id>` element inside it. One names the configuration; the other marks an identifier property in the mapping model.

## 3. Sample data and Java classes

### 3.1. The customer table

The following DDL uses standard SQL types; for example, it can be practiced on PostgreSQL:

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    contact_email VARCHAR(200),
    credit_limit DECIMAL(15, 2),
    enabled BOOLEAN
);

INSERT INTO customer (
    customer_id, customer_name, contact_email, credit_limit, enabled
)
VALUES (
    101, 'Nguyễn An', 'an@example.test', 5000000.00, TRUE
);

INSERT INTO customer (
    customer_id, customer_name, contact_email, credit_limit, enabled
)
VALUES (
    102, 'Trần Bình', NULL, 2000000.00, FALSE
);
```

### 3.2. The CustomerSummary class

```java
package example.customers;

import java.math.BigDecimal;

public class CustomerSummary {
    private Long id;
    private String name;
    private String email;
    private BigDecimal creditLimit;
    private Boolean enabled;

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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

The bean has a default no-argument constructor and explicit setters. MyBatis can infer target types such as `Long`, `String`, `BigDecimal`, and `Boolean` from the Java model to use the appropriate handlers.

The names `customer_name` and `contact_email` do not match `name` and `email`. Therefore, declaring column–property pairs keeps the contract independent of guessing domain names.

### 3.3. Mapper interface

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerSummary findById(@Param("id") Long id);

    List<CustomerSummary> findByEnabled(
        @Param("enabled") boolean enabled
    );

    List<CustomerSummary> findAll();
}
```

The three methods have different conditions and result counts, but all use `CustomerSummary` as the single-row type.

## 4. Declaring once and referencing across multiple statements

Complete mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerSummaryMap"
               type="example.customers.CustomerSummary"
               autoMapping="false">
        <id property="id" column="customer_id"/>
        <result property="name" column="customer_name"/>
        <result property="email" column="contact_email"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="enabled" column="enabled"/>
    </resultMap>

    <select id="findById" resultMap="customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        WHERE customer_id = #{id}
    </select>

    <select id="findByEnabled" resultMap="customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        WHERE enabled = #{enabled}
        ORDER BY customer_id
    </select>

    <select id="findAll" resultMap="customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        ORDER BY customer_id
    </select>
</mapper>
```

Each statement only needs `resultMap="customerSummaryMap"`. When the `email` property name or `creditLimit` mapping needs to change, there is a single shared definition to check against.

Sharing does not turn the queries into the same SQL statement. `findById` still filters by ID; `findByEnabled` still filters by enabled status; `findAll` still reads the full set matching its query.

### resultMap describes each object, not the List

`type="example.customers.CustomerSummary"` is the type of a single mapped object. The interface determines whether the mapper returns a single object or `List<CustomerSummary>`.

Do not change `type` to `java.util.List` just because a statement is called through a method returning a list. Nor is there any need to create three identical resultMaps simply because the three methods return different numbers of rows.

## 5. Meaning of id, result, and autoMapping

### 5.1. The id element

```xml
<id property="id" column="customer_id"/>
```

Marks an identifier property in the result configuration. Identifier information is especially important when extending to nested result mappings, where MyBatis needs to distinguish objects across multiple SQL rows.

It does not:

- Create a `PRIMARY KEY` in the table.
- Generate a new ID on insert.
- Replace a `WHERE` clause with a lookup by key.
- Automatically add `DISTINCT` to the SQL statement.

### 5.2. The result element

```xml
<result property="email" column="contact_email"/>
```

Declares a source–target pair for a regular value. `property` is the Java name; `column` describes the result column that MyBatis reads.

Under the typical configuration with `useColumnLabel=true`, SQL aliases are part of this contract. If you change the query to:

```sql
SELECT contact_email AS email_address
FROM customer;
```

the mapping needs to match the `email_address` label if that result is used.

### 5.3. autoMapping=false

This declaration disables automatic mapping by convention on that resultMap. Properties that need to be populated must be declared with appropriate configuration.

It does not force SQL to return only the listed columns. Extra columns may simply go unused. Nor does it prove on its own that every required property has received data.

An explicit resultMap still needs to be checked against the actual column list of every query that uses it.

## 6. Full identifier consists of namespace and local name

For the example mapper, the full name is:

```text
example.customers.CustomerMapper.customerSummaryMap
```

The full name is formed from:

```text
namespace + "." + resultMap id
```

Within the same namespace, the short reference is sufficient:

```xml
resultMap="customerSummaryMap"
```

The full reference can also be written:

```xml
resultMap="example.customers.CustomerMapper.customerSummaryMap"
```

Rules to keep:

- A resultMap ID must be unique within its namespace.
- Two different namespaces can have the same local name.
- References must match the declared identifier exactly.
- Use the local name when declaring `id`; use the full name when referencing across namespaces.

The XML filename is not the namespace. Renaming the file does not automatically change the mapping identifier; changing the `namespace` attribute affects full references.

## 7. Referencing a resultMap from another namespace

Suppose a report mapper also needs to return `CustomerSummary`.

Interface:

```java
package example.reports;

import example.customers.CustomerSummary;
import java.util.List;

public interface CustomerReportMapper {
    List<CustomerSummary> listEnabledCustomers();
}
```

Report mapper XML:

```xml
<mapper namespace="example.reports.CustomerReportMapper">
    <select id="listEnabledCustomers"
            resultMap="example.customers.CustomerMapper.customerSummaryMap">
        SELECT
            customer_id,
            customer_name,
            contact_email,
            credit_limit,
            enabled
        FROM customer
        WHERE enabled = TRUE
        ORDER BY customer_id
    </select>
</mapper>
```

Here, the full name is required because `customerSummaryMap` is declared in another namespace.

### Conditions for reuse to work

Both the original definition and the referencing mapper must be loaded into the same MyBatis configuration. Placing an XML file on disk does not automatically mean the application has registered or discovered it.

If the application has multiple `SqlSessionFactory` instances, do not assume a mapping loaded into one factory is present in another. Each factory uses its own configuration.

When using Spring Boot, check the mapper registration mechanism and the configured XML resource locations. Having the interface present does not prove that every resource containing a resultMap has been loaded in the right place.

### Reuse creates an intentional dependency

The report mapper depends on both the identifier and the contract of `customerSummaryMap`. If the original mapping changes `type`, changes the result column label it reads, or changes the target property, the report mapper must also be reviewed.

Do not share a mapping just because two mappings happen to share a few fields today. Share when they represent the same result structure with compatible semantics.

## 8. Reusing a mapping vs. reusing a column list

In the full example, the column list is repeated across three queries. This SQL part can be extracted using `<sql>` and `<include>`:

```xml
<sql id="customerSummaryColumns">
    customer_id,
    customer_name,
    contact_email,
    credit_limit,
    enabled
</sql>

<select id="findAll" resultMap="customerSummaryMap">
    SELECT <include refid="customerSummaryColumns"/>
    FROM customer
    ORDER BY customer_id
</select>
```

This replaces the body of `findAll` in the example rather than adding a statement with a duplicate ID.

The two forms of reuse are independent:

| Mechanism | Shared content |
|---|---|
| `resultMap="customerSummaryMap"` | Rules for mapping result columns to Java |
| `<include refid="customerSummaryColumns"/>` | SQL text fragment inserted into the statement |

A resultMap does not select columns for SQL on its own. A SQL fragment does not determine the Java object receiving the result.

If a fragment uses a table alias such as `c.customer_id`, statements reusing it must provide that matching alias. If the resultMap expects the `customer_id` label, the fragment or SQL statement must preserve that label contract as well.

## 9. Every sharing statement must provide a compatible contract

### 9.1. Same object type

`customerSummaryMap` has `type="CustomerSummary"`. It does not turn into a different Java type just because an interface declares a method returning another type.

If two APIs need different structures, declare the appropriate mappings and DTOs. Trying to reuse one mapping and relying on casts or coincidental field names makes the contract hard to control.

### 9.2. Same meaningful column labels

Two queries may read from different tables or views and still reuse a mapping if they return compatible labels and data types.

Conversely, a query that still reads the `customer` table but changes `contact_email AS mail` no longer preserves the label expected by the current mapping.

### 9.3. Do not equate an unselected column with a NULL column

If a query selects only `customer_id` and `customer_name` while using a five-property mapping, the remaining properties may remain unpopulated. That does not mean the corresponding columns in the database are NULL.

If this is an intentional summary query, a DTO or resultMap tailored to the selected data expresses the contract more clearly than using a full object with missing fields.

### 9.4. Data type compatibility

A `credit_limit` column read from `DECIMAL` is different from an expression returning a formatted string such as `'5.000.000 đ'`. Keeping the same alias does not make the two types equivalent.

Special cases may need the corresponding `javaType`, `jdbcType`, or `typeHandler`, but a shared contract should not be changed without considering all statements referencing it.

## 10. Extending a definition with extends

In addition to having multiple statements use the same resultMap, one resultMap can inherit mappings from another definition.

Example adding definitions with separate names:

```xml
<resultMap id="customerBaseMap"
           type="example.customers.CustomerSummary"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>
</resultMap>

<resultMap id="customerExpandedMap"
           type="example.customers.CustomerSummary"
           extends="customerBaseMap"
           autoMapping="false">
    <result property="email" column="contact_email"/>
    <result property="creditLimit" column="credit_limit"/>
    <result property="enabled" column="enabled"/>
</resultMap>
```

`customerExpandedMap` inherits the ID and name mappings, then adds the remaining mappings.

Here `extends` is a relationship between **mapping configurations**. It does not create Java class inheritance, does not copy SQL statements, and does not generate mapper methods.

Use `extends` when there is a meaningful shared base set of mappings. For a single structure used by multiple statements, referencing one resultMap directly is usually enough; there is no need to create an inheritance chain just to save a few lines of XML.

Just like statement references, an `extends` reference to another namespace requires the full identifier and the base definition must be in the active configuration.

## 11. Calling the mapper and verifying actual values

The following code assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper XML is registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    CustomerSummary customer = mapper.findById(101L);
    java.util.List<CustomerSummary> enabledCustomers =
        mapper.findByEnabled(true);
    java.util.List<CustomerSummary> allCustomers = mapper.findAll();

    if (customer == null) {
        throw new IllegalStateException("Sample customer not found");
    }

    System.out.println(customer.getName());
    System.out.println(customer.getEmail());
    System.out.println(enabledCustomers.size());
    System.out.println(allCustomers.size());
}
```

The three methods use the same configuration to read each row. What needs to be verified are fields such as `name`, `email`, and `creditLimit`, not just that the mapper returned a non-null object.

For a method returning a single bean:

- Zero rows return `null` in this standard query case.
- One row maps to one object.
- More than one row is a result-count error; MyBatis does not silently pick the first row.

For a method returning a list, each row is mapped using the same resultMap into an element. Reusing an identifier does not change these cardinality rules.

## 12. Diagnosing identifier and data errors

| Symptom | What to check |
|---|---|
| Referenced resultMap not found | Local name, namespace, full name, and XML loading |
| Duplicate definition on startup | Are there two resultMaps with the same ID in the same namespace, or is the same resource registered improperly |
| Cross-namespace reference does not work | Is the base definition in the same configuration/factory and is the reference name fully qualified |
| Object has many NULL fields | Does SQL return all required columns with matching labels; how is `autoMapping` configured |
| Same mapping, but one query produces wrong data | Did that query change an alias, expression type, or column meaning |
| Incompatible return type | Are the resultMap `type` and the object type expected by the interface aligned |
| Mapper fails after renaming namespace | Were all full references updated alongside the change |

An identifier-not-found error is a configuration issue. A missing `email` property while the statement executes is a result-contract issue. Distinguish the two groups to avoid editing namespaces when the real cause is an alias or column list.

Disabling automatic mapping does not create an error check for every missing column. A mapping can load validly while a query still fails to supply all the data the application needs.

## 13. Controlled reuse practice

Using the schema and mapper in this lesson:

1. Read customer `101` via `findById`, then find the same customer in `findAll`; compare all five properties.
2. Call `findByEnabled(true)` and identify which parts belong to SQL and which belong to the shared resultMap.
3. Read customer `102` to distinguish a NULL email from a mapping that fails to receive the email column.
4. Extract the column list into `<sql>` while keeping the resultMap reference; explain how the two reuse mechanisms differ.
5. Create the report mapper referencing the full identifier and ensure both XML files are loaded into the same practice configuration.
6. In a separate change, alias `contact_email` to `mail` in one query; point out which contract is broken before fixing the configuration consistently.

A resultMap reuses well when its identifier is stable, its target type is clear, and all referencing statements supply compatible data. When changing SQL or the Java model, review all places using that definition to keep results consistent.
