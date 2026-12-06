# Inheriting resultMap Configuration with extends

Many read structures share a common group of base fields: ID, name, or business code. One query needs only that base group, while a detail query also needs email, credit limit, and active status. Repeating every column–property pair across each resultMap makes definitions prone to drifting apart when edited at different times.

In the **resultMap** chapter of MYBATIS, the `extends` attribute allows a resultMap to inherit mappings from another resultMap and then add or override mappings as needed. This mechanism supports Java applications that write SQL explicitly while keeping JDBC-to-object conversion consistent.

This lesson builds base and detail customer mappings, demonstrates overriding a property, cross-namespace referencing, and the limitations to understand before using inheritance.

## 1. What configuration does extends inherit?

```xml
<resultMap id="customerDetailMap"
           type="example.customers.CustomerDetailView"
           extends="customerBaseMap"
           autoMapping="false">
    <result property="email" column="email_address"/>
</resultMap>
```

This declaration means:

1. Locate the base resultMap identified by `customerBaseMap`.
2. Reuse compatible mappings from the base definition.
3. Combine them with the mappings declared in `customerDetailMap`.
4. Use the combined configuration to build `CustomerDetailView` objects when a statement references it.

`extends` does not execute the base mapper's queries. Nor does it invoke a Java method on a superclass when reading each row. The inheritance relationship is processed as part of mapping configuration.

We can distinguish:

| Mechanism | What is reused |
|---|---|
| Multiple statements sharing `resultMap="customerDetailMap"` | An entire existing result definition |
| A resultMap with `extends="customerBaseMap"` | Base mappings to form a different result definition |
| Java `class A extends B` | Java properties, methods, and type hierarchy |
| SQL fragment with `<include>` | A snippet of SQL text |

The four mechanisms do not substitute for one another.

## 2. Practice schema and Java model

### 2.1. The customer table

The following SQL examples can be practiced on PostgreSQL:

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(200),
    credit_limit NUMERIC(15, 2),
    is_active BOOLEAN
);

INSERT INTO customer (
    customer_id, full_name, email_address, credit_limit, is_active
)
VALUES (
    101, 'Nguyễn An', 'an@example.test', 5000000.00, TRUE
);

INSERT INTO customer (
    customer_id, full_name, email_address, credit_limit, is_active
)
VALUES (
    102, 'Trần Bình', NULL, 2000000.00, FALSE
);
```

### 2.2. Base DTO

```java
package example.customers;

public class CustomerBaseView {
    private Long id;
    private String name;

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
}
```

### 2.3. Detail DTO

```java
package example.customers;

import java.math.BigDecimal;

public class CustomerDetailView extends CustomerBaseView {
    private String email;
    private BigDecimal creditLimit;
    private Boolean active;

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

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

This example uses both Java inheritance and resultMap inheritance so the relationship is easy to observe. However, resultMap `extends` does not generate `extends CustomerBaseView` in Java.

A base resultMap and a child resultMap can also share the exact same Java class. What must be ensured is that the child resultMap's target class accepts all inherited properties with compatible types. If two independent classes happen to have compatible properties, configuration inheritance does not put them into a Java class hierarchy either.

## 3. Declaring base and child mappings

Mapper interface:

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerBaseView> findBaseViews();

    CustomerDetailView findDetailById(@Param("id") Long id);

    CustomerDetailView findDisplayById(@Param("id") Long id);
}
```

XML for the base and detail flows:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerBaseMap"
               type="example.customers.CustomerBaseView"
               autoMapping="false">
        <id property="id" column="customer_id"/>
        <result property="name" column="full_name"/>
    </resultMap>

    <resultMap id="customerDetailMap"
               type="example.customers.CustomerDetailView"
               extends="customerBaseMap"
               autoMapping="false">
        <result property="email" column="email_address"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="active" column="is_active"/>
    </resultMap>

    <select id="findBaseViews" resultMap="customerBaseMap">
        SELECT customer_id, full_name
        FROM customer
        ORDER BY customer_id
    </select>

    <select id="findDetailById" resultMap="customerDetailMap">
        SELECT
            customer_id,
            full_name,
            email_address,
            credit_limit,
            is_active
        FROM customer
        WHERE customer_id = #{id}
    </select>
</mapper>
```

The `findDisplayById` method is used in the override section below; when assembling the example, add the corresponding resultMap and statement to the same mapper.

### Effective mappings in the child configuration

| Property | Result column | Declaration source |
|---|---|---|
| `id` | `customer_id` | Base mapping |
| `name` | `full_name` | Base mapping |
| `email` | `email_address` | Child mapping |
| `creditLimit` | `credit_limit` | Child mapping |
| `active` | `is_active` | Child mapping |

Statements only need to reference `customerDetailMap`. Do not write `resultMap="customerBaseMap,customerDetailMap"` expecting the two configurations to merge.

## 4. type and autoMapping must still be specified on each resultMap

### 4.1. type is the target class of the current configuration

The child mapping declares:

```xml
type="example.customers.CustomerDetailView"
```

so MyBatis knows to instantiate a detail object. Do not omit the target type assuming `extends` will infer the exact subclass you want.

If the child mapping specifies a type lacking the `name` property or unable to accept the type required by the base mapping, inheritance produces an incompatible configuration. Errors may appear at configuration load time or during data reading, depending on the exact case.

The return type on the interface must also be compatible with the object actually created by the resultMap. `extends` does not make an arbitrary cast valid.

### 4.2. autoMapping is a per-configuration policy

Do not treat `extends` as copying every attribute of the parent XML tag verbatim. The `autoMapping` policy should be read on the current resultMap; when omitted, behavior depends on global settings and mapping context.

The example explicitly sets `autoMapping="false"` on both base and child so all active properties come from explicit mappings. That avoids relying on camelCase rules for the `credit_limit`–`creditLimit` pair.

If a new property is added to the Java class and SQL uses `SELECT *`, enabling auto-mapping on the child configuration can alter the object shape beyond the inherited mapping group. Choose that policy deliberately.

## 5. Overriding a mapping by property

Suppose a screen wants to display the name together with the customer code:

```text
Nguyễn An #101
```

You do not need to duplicate all detail mappings. You can create another child configuration and redeclare the `name` property:

```xml
<resultMap id="customerDisplayMap"
           type="example.customers.CustomerDetailView"
           extends="customerDetailMap"
           autoMapping="false">
    <result property="name" column="display_name"/>
</resultMap>
```

Corresponding statement:

```xml
<select id="findDisplayById" resultMap="customerDisplayMap">
    SELECT
        customer_id,
        CONCAT(full_name, ' #', customer_id) AS display_name,
        email_address,
        credit_limit,
        is_active
    FROM customer
    WHERE customer_id = #{id}
</select>
```

For regular property mappings, declaring the same `property` in the child configuration replaces the corresponding inherited mapping. Here:

```text
customerDetailMap.name  ← full_name
customerDisplayMap.name ← display_name
```

`customerDetailMap` retains its original mapping. Adding a child configuration does not retroactively modify the base configuration.

### Overriding does not patch individual XML attributes

When redeclaring a mapping for the same property, treat it as a full replacement mapping. If the base mapping had a special `javaType`, `jdbcType`, or `typeHandler` that the new mapping still needs, specify the required information again.

Do not assume changing only `column` preserves all custom settings from the old element automatically. The new mapping may infer types or resolve handlers differently.

### Preserving identity role when overriding an ID

If you need to change the source of an identifier property, declare it with `<id>` accordingly:

```xml
<id property="id" column="archived_customer_id"/>
```

Do not replace an `<id>` mapping with a `<result>` for the same property and forget it still needs its identifier role, especially if the configuration is used in nested result mappings.

## 6. Omitting a declaration does not remove it

A child mapping that inherits `email` without mentioning `email` still receives that mapping.

```xml
<resultMap id="anotherDetailMap"
           type="example.customers.CustomerDetailView"
           extends="customerDetailMap"
           autoMapping="false">
    <!-- Omitting email does not remove email from the inherited configuration. -->
</resultMap>
```

If a query should not include `email` in its result contract, pick a suitable DTO/resultMap or a smaller base definition. Do not treat omitting a column from `SELECT` as an intentional way to delete a mapping.

When a column is not selected, the property remains unpopulated, which is different from a SQL NULL value and different from a model without an email field.

A base definition should contain only mappings that all child configurations genuinely share. Putting too many fields in the base makes child configurations hard to narrow down later.

## 7. Referencing extends across namespaces

The local name `customerBaseMap` resolves within the current namespace. When another mapper needs to inherit this definition, use the full name:

```xml
<mapper namespace="example.reports.CustomerReportMapper">
    <resultMap id="customerReportMap"
               type="example.customers.CustomerDetailView"
               extends="example.customers.CustomerMapper.customerBaseMap"
               autoMapping="false">
        <result property="email" column="email_address"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="active" column="is_active"/>
    </resultMap>

    <select id="findCustomersForReport" resultMap="customerReportMap">
        SELECT
            customer_id,
            full_name,
            email_address,
            credit_limit,
            is_active
        FROM customer
        ORDER BY customer_id
    </select>
</mapper>
```

Corresponding interface:

```java
package example.reports;

import example.customers.CustomerDetailView;
import java.util.List;

public interface CustomerReportMapper {
    List<CustomerDetailView> findCustomersForReport();
}
```

The full name is formed from:

```text
namespace of base mapping + "." + id of base mapping
```

Both the base definition and the child configuration must be loaded into the same MyBatis configuration. If the application has multiple `SqlSessionFactory` instances, do not assume a resultMap in one factory exists in another.

Renaming the base namespace or ID affects all full `extends` references. Renaming the XML file does not automatically fix internal identifiers.

## 8. Keep inheritance chains short and acyclic

The display screen example uses a chain:

```text
customerBaseMap
    → customerDetailMap
        → customerDisplayMap
```

To know which column populates `name` at the final level, you must read both the base declaration and the overrides at subsequent levels.

MyBatis does not support a multi-parent list syntax such as:

```xml
<!-- Not a valid way to declare multiple base resultMaps with extends. -->
<resultMap id="combinedMap" extends="baseMap,contactMap" .../>
```

`extends` references one base definition. If you need to combine responsibilities, reorganize the base, child configurations, or relationship mappings appropriately.

Do not create cycles such as:

```text
mapA extends mapB
mapB extends mapA
```

A child configuration must have a resolvable base. Deep chains or complex cross-dependencies also make debugging harder, even without cycles.

You can keep a longer chain when truly meaningful, provided you know what responsibility each level adds. Do not add an extra level just to avoid repeating a tiny XML element.

## 9. Configuration inheritance does not inherit SQL queries

`customerDetailMap` has a mapping for `email_address`, yet the SQL statement must still select that column with the matching label.

`extends` does not automatically add:

- Column lists to `SELECT`.
- `JOIN` clauses to tables holding extra data.
- Status conditions or tenant restrictions.
- `ORDER BY`, pagination, or uniqueness criteria.
- `WHERE` conditions by ID.

If a parent query previously filtered by tenant, reusing its resultMap does not carry that filter into child queries. Mappings and query filters are separate contracts that must each be ensured.

To reuse a column list, use a SQL fragment:

```xml
<sql id="customerDetailColumns">
    customer_id,
    full_name,
    email_address,
    credit_limit,
    is_active
</sql>
```

and `<include refid="customerDetailColumns"/>` in the appropriate statements. That is SQL reuse, not an automatic effect of `extends`.

## 10. Complex mappings that need careful reading when inherited

### 10.1. association and collection

Relationship mappings in the base become part of the child configuration. That brings along requirements for aliases, prefixes, identifiers, and matching result shapes.

Do not inherit a base containing a collection when the child query only provides flat columns and expect the relationship to populate itself. If a relationship uses a nested query, evaluate the impact on query count rather than looking only at saved lines of XML.

### 10.2. Constructor mapping

Constructor mapping has its own resolution rules. When a child configuration declares constructor mappings, do not assume constructor arguments from the base merge into the child constructor as simply as bean property lists.

Check the actual constructor on the target type, the parameter order or names used, and each value's type. When using an immutable model, verify the constructor contract independently of bean setter inheritance assumptions.

### 10.3. Does not copy every configuration element verbatim

`extends` primarily reuses result mappings. Do not treat it as copying the entire XML block and tweaking a few lines, including all resultMap attributes and other control structures.

Settings such as target type, auto-mapping, or discriminator must be determined according to the current configuration's role. For advanced cases, inspect the effective result structure instead of reasoning purely from a "superclass–subclass" analogy.

## 11. Calling the mapper and verifying data sources

The following code assumes `SqlSessionFactory sqlSessionFactory` is configured and all statements from the example are registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    java.util.List<CustomerBaseView> baseViews = mapper.findBaseViews();
    CustomerDetailView detail = mapper.findDetailById(101L);
    CustomerDetailView display = mapper.findDisplayById(101L);

    if (detail == null || display == null) {
        throw new IllegalStateException("Sample customer not found");
    }

    System.out.println(baseViews.size());
    System.out.println(detail.getName());
    System.out.println(detail.getEmail());
    System.out.println(display.getName());
}
```

With the sample data:

```text
detail.name  = Nguyễn An
display.name = Nguyễn An #101
```

Both objects still receive the same ID and email from the active inherited mappings. The override only changes the source of `name` in `customerDisplayMap`.

Checking that an object is non-null is not enough to prove inheritance works. Verify inherited properties, added properties, and overridden properties with concrete values.

## 12. Common errors when using extends

| Symptom | Cause to check | Resolution |
|---|---|---|
| Base mapping cannot be resolved | Wrong ID, missing namespace, or base XML not loaded | Use exact identifier and register resources in the same configuration |
| Child does not receive base properties | Incompatible target type or SQL not returning expected labels | Check Java class and inherited column contract |
| Overridden property converts incorrectly | Replacement mapping lacks needed handler or custom types | Declare all required settings on the replacement mapping |
| ID stops acting as identifier in nested mapping | Overrode `<id>` with a regular `<result>` mapping | Keep the `<id>` element where needed |
| Field omitted in child still gets populated | Mapping is still inherited from base | Choose a smaller base or a separate configuration |
| Adding a field to base alters many child queries | Base is a shared contract across configurations | Review all inheriting maps before changing the base |
| Child results miss data even though config loads | Expected `extends` to add SELECT or JOIN clauses | Update SQL to supply all required columns |
| Unexpected auto-mapping behavior | Policy not declared explicitly on current resultMap | Set local `autoMapping` and review global config |

A shared base definition is a centralized point of change. Modifying a base mapping can affect many statements without touching their XML directly, so track which child configurations depend on it.

## 13. Practice exercises

Using the data and mapper from this lesson:

1. Read the base list and detail object for customer `101`; identify which properties come from the base mapping.
2. Read using `customerDisplayMap`; verify that `name` changed source while ID, email, credit limit, and status remain correct.
3. Temporarily omit `email` from a child configuration extending `customerDetailMap`; explain why the email mapping is still inherited.
4. Change the source alias of an overridden property and identify which column the new query must return.
5. Create a report mapper inheriting by full name; confirm both namespaces are loaded into the same practice configuration.
6. Analyze adding a property to the base mapping: which queries must be reviewed for column lists and target types?

Use `extends` effectively when a base mapping group has stable semantics, target types are compatible, and each child configuration clearly expresses its additions or overrides. SQL must still supply the exact data for the effective configuration, regardless of how many levels reuse the XML.
