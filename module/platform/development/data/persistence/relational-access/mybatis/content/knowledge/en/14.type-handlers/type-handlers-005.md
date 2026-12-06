# EnumTypeHandler and Mapping Enums by Name

A Java property of an enum type constrains the set of valid values in code, such as an order status having only `CREATED`, `PAID`, or `CANCELLED`. When storing that property, the application must also define the SQL representation: the enum constant name, the ordinal position, or a dedicated business code.

In the **TypeHandler** chapter of MYBATIS, `EnumTypeHandler` performs enum mapping by name. MyBatis still lets you proactively write SQL and map parameters and results back to Java objects; the handler is responsible for converting values at the JDBC boundary according to a defined rule.

This lesson uses an order status enum with a `VARCHAR` column. The SQL examples fit PostgreSQL. This maps a Java enum to a standard text column rather than using PostgreSQL's native enum type.

## 1. Contract of EnumTypeHandler

With the enum:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

the main rule is:

```text
Write direction:
OrderStatus.PAID → name "PAID" → JDBC parameter → SQL column

Read direction:
String "PAID" from JDBC → OrderStatus.PAID → Java property
```

In the write direction, the handler uses `Enum.name()`. In the read direction for non-NULL values, it picks the corresponding constant by name through `Enum.valueOf` semantics.

| Java Value | Corresponding Text Data |
|---|---|
| `OrderStatus.CREATED` | `CREATED` |
| `OrderStatus.PAID` | `PAID` |
| `OrderStatus.CANCELLED` | `CANCELLED` |
| NULL | SQL NULL when binding and schema permit |

The handler needs to know the concrete enum class. The string `PAID` does not by itself identify whether it belongs to `OrderStatus` or another enum that also has a `PAID` constant.

## 2. name(), toString(), Display Labels, and Business Codes

An enum can carry a display label:

```java
package example.orders;

public enum OrderStatus {
    CREATED("Mới tạo"),
    PAID("Đã thanh toán"),
    CANCELLED("Đã hủy");

    private final String label;

    OrderStatus(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }

    @Override
    public String toString() {
        return label;
    }
}
```

With `OrderStatus.PAID`:

```java
OrderStatus status = OrderStatus.PAID;

System.out.println(status.name());     // PAID
System.out.println(status.getLabel()); // Đã thanh toán
System.out.println(status.toString()); // Đã thanh toán
```

`EnumTypeHandler` still stores `PAID`. Overriding `toString` does not change this handler's rule.

Similarly, adding a `code` field, a JSON annotation, or a multilingual label does not automatically make `EnumTypeHandler` use those values. The handler maps the Java constant name.

This allows changing display labels without changing stored status strings. However, if the constant name itself is changed, that alters the storage contract.

## 3. When Does MyBatis Select This Handler?

`EnumTypeHandler` is the typical default handler for enums in MyBatis when no other configuration replaces the rule for the relevant type.

For example, the default choice can be explicitly declared in configuration:

```xml
<settings>
    <setting name="defaultEnumTypeHandler"
             value="org.apache.ibatis.type.EnumTypeHandler"/>
</settings>
```

You do not need to manually register an instance for every mapper call. MyBatis can determine the concrete enum from the property type, result type, or `javaType` configuration to instantiate and use the appropriate handler.

However, the application can:

- Change `defaultEnumTypeHandler`.
- Register a handler for a specific enum.
- Specify `typeHandler` on a parameter mapping or result mapping.

Therefore, merely seeing a property named `status` is not enough to assert it is stored by `name()`. You must check the Java type and the effective configuration scope.

## 4. Choosing an Appropriate SQL Column

Illustrative schema:

```sql
CREATE TABLE order_record (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(32),
    total NUMERIC(15, 2) NOT NULL,
    CONSTRAINT ck_order_record_status
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED'))
);

INSERT INTO order_record (order_id, tenant_id, status, total)
VALUES
    (1001, 1, 'CREATED', 250000.00),
    (1002, 1, NULL, 120000.00);
```

The `status` column intentionally allows NULL so we can observe the handler's read/write behavior. In PostgreSQL, the `CHECK` constraint above does not replace `NOT NULL`. If business rules require a status, declare `NOT NULL` and apply corresponding validation.

The column length must accommodate all valid enum names. A new constant with a longer name does not automatically expand the table's `VARCHAR`.

The `CHECK` constraint protects the set of strings written across write paths, yet it still must be updated in coordination if the status set changes. The Java enum and the SQL constraint are two definitions that must reflect the same business contract.

## 5. Java Objects and Mapper

### 5.1. OrderRecord

```java
package example.orders;

import java.math.BigDecimal;

public class OrderRecord {
    private Long id;
    private Long tenantId;
    private OrderStatus status;
    private BigDecimal total;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

The type of `status` is `OrderStatus`, not `String`. This gives MyBatis a concrete Java type to select the handler and lets the calling layer work with the enum after reading.

### 5.2. Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderRecordMapper {
    int insert(OrderRecord order);

    OrderRecord findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    List<OrderRecord> findByStatus(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status
    );

    int updateStatus(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("status") OrderStatus status
    );
}
```

The example allows finding records with NULL status by passing NULL into `findByStatus`. This is a policy of the statement declared below, not an inherent rule of the enum handler.

## 6. XML Mapper Using Default Name Mapping

```xml
<mapper namespace="example.orders.OrderRecordMapper">
    <resultMap id="orderRecordMap"
               type="example.orders.OrderRecord"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="status"
                column="status"
                javaType="example.orders.OrderStatus"
                jdbcType="VARCHAR"/>
        <result property="total" column="total"/>
    </resultMap>

    <insert id="insert" parameterType="example.orders.OrderRecord">
        INSERT INTO order_record (order_id, tenant_id, status, total)
        VALUES (
            #{id},
            #{tenantId},
            #{status,jdbcType=VARCHAR},
            #{total,jdbcType=NUMERIC}
        )
    </insert>

    <select id="findById" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
          AND order_id = #{id}
    </select>

    <select id="findByStatus" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="status == null">
                AND status IS NULL
            </when>
            <otherwise>
                AND status = #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR}
            </otherwise>
        </choose>
        ORDER BY order_id
    </select>

    <update id="updateStatus">
        UPDATE order_record
        SET status = #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR}
        WHERE tenant_id = #{tenantId}
          AND order_id = #{id}
    </update>
</mapper>
```

With `defaultEnumTypeHandler` configured as `EnumTypeHandler` and no other handler overriding `OrderStatus`, enum parameters and enum results are converted by name.

The `resultMap` declares `javaType` to make the target enum explicit. On simple beans, MyBatis can often infer it from the `status` property; explicit declaration helps when reading and verifying the contract.

In multi-parameter methods, `javaType` on the placeholder makes the named parameter's enum type clear. SQL values are still bound via `#{...}`.

## 7. Writing and Reading Back an Enum

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is already configured with the lesson's mapper and enum registered:

```java
OrderRecord input = new OrderRecord();
input.setId(2001L);
input.setTenantId(1L);
input.setStatus(OrderStatus.PAID);
input.setTotal(new java.math.BigDecimal("350000.00"));

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    int affectedRows = mapper.insert(input);

    if (affectedRows != 1) {
        throw new IllegalStateException("Could not insert order");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    OrderRecord stored = mapper.findById(1L, 2001L);

    if (stored == null) {
        throw new IllegalStateException("Saved order not found");
    }

    System.out.println(stored.getStatus() == OrderStatus.PAID);
    System.out.println(stored.getStatus().name());
    System.out.println(stored.getStatus().getLabel());
}
```

Expected output:

```text
true
PAID
Đã thanh toán
```

A direct SQL query:

```sql
SELECT status
FROM order_record
WHERE order_id = 2001;
```

will show `PAID`. If Java logs `stored.getStatus()` and prints the Vietnamese label due to `toString`, that does not mean the database stored that label.

When using MyBatis-Spring in Spring Boot, transactions are usually managed by Spring services instead of manual `SqlSession` calls. The enum conversion rules do not change merely because transaction boundaries are managed differently.

## 8. NULL Is a Distinct State

For record 1002, JDBC reads `status` as SQL NULL. `EnumTypeHandler` returns Java `null` instead of calling `Enum.valueOf` with a name string.

In the NULL parameter write direction, MyBatis's TypeHandler mechanism and JDBC handle NULL binding; `jdbcType=VARCHAR` clarifies the column type on the example's placeholder. Whether the column allows NULL is still decided by the schema and business logic.

The handler does not automatically turn NULL into `CREATED`, `UNKNOWN`, or the first enum constant.

Distinguish:

```text
No record matching the ID
    → findById returns a null result object in this ordinary query.

Record exists, status column is NULL
    → returns an OrderRecord with a null status property.
```

In search conditions, binding NULL into `status = ?` does not turn into `status IS NULL`. That is why `findByStatus` in the example chose a separate `IS NULL` SQL branch.

In `UPDATE`, `SET status = ?` with a NULL parameter means assigning NULL if the column permits it. That meaning differs from equality comparisons in `WHERE`.

## 9. Enum Names Must Match Exactly

Reading by name is strict:

| String from SQL Column | With This Lesson's Enum |
|---|---|
| `PAID` | Read as `OrderStatus.PAID` |
| `paid` | Not the declared constant name |
| ` PAID ` | Contains whitespace, does not match exact name |
| `Đã thanh toán` | Is the label, not `name()` |
| Empty string | No constant has an empty name |
| `REFUNDED` | No corresponding constant exists |
| SQL NULL | Read as Java `null` |

`EnumTypeHandler` does not automatically trim, change case, or translate labels. SQL comparison collation does not alter `Enum.valueOf` rules in Java.

If a legacy system stores codes under a different convention, you need either data normalization or a handler with an explicit conversion contract. Do not rename columns or aliases hoping to fix a mismatched enum code.

## 10. Unknown Values Fail Rather Than Picking a Default

If a legacy text column contains `REFUNDED` while the enum only has the three constants in this lesson, reading cannot locate a matching constant. The calling layer may receive a read/conversion exception wrapped by MyBatis or the framework, with a root cause pointing to the missing enum constant.

A cause message may look like:

```text
No enum constant example.orders.OrderStatus.REFUNDED
```

The exact outer exception class and name depend on the execution path. What matters is that the mapper does not silently return NULL or pick `CREATED` for an unknown value.

In a list query, a single row with an unreadable status can fail the entire call. Do not treat earlier elements as a complete, mapper-accepted result list.

The lesson's main schema has a `CHECK` constraint so `REFUNDED` cannot be inserted directly without altering the constraint. These invalid-data examples apply when dealing with legacy data, unconstrained columns, or constraints/configurations that changed relative to the application version reading them.

Adding an `UNKNOWN` constant does not automatically map every unfamiliar code to `UNKNOWN`. `EnumTypeHandler` only selects `UNKNOWN` when the string read back is literally `UNKNOWN` and that constant actually exists.

## 11. Assigning EnumTypeHandler to a Specific Enum

You can register by Java type in configuration:

```xml
<typeHandlers>
    <typeHandler javaType="example.orders.OrderStatus"
                 handler="org.apache.ibatis.type.EnumTypeHandler"/>
</typeHandlers>
```

MyBatis uses the concrete `OrderStatus` class to instantiate the appropriate handler. There is no need to write a subclass merely to repeat `name()`/`valueOf` for this enum.

This registration makes sense when the application mixes multiple enum strategies and wants to choose per type. It must be placed in the right `Configuration`/`SqlSessionFactory` serving the mapper.

A handler registered for another enum does not automatically apply to `OrderStatus` just because the two enums share constant names. The concrete Java class remains part of the conversion contract.

## 12. Selecting a Handler Locally on Results and Parameters

In an application with a different enum default, you can specify it explicitly on the mapping:

```xml
<result property="status"
        column="status"
        javaType="example.orders.OrderStatus"
        jdbcType="VARCHAR"
        typeHandler="org.apache.ibatis.type.EnumTypeHandler"/>
```

On the parameter side, you can write:

```xml
#{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR,typeHandler=org.apache.ibatis.type.EnumTypeHandler}
```

These are intentional alternative or supplemental configuration options for the corresponding positions. There is no need to add every registration style to the same application just to make mappings look thorough.

The key is keeping both directions consistent:

```text
Write handler chooses name-based representation
    ↔
Read handler understands the same name-based representation
```

If you only force `resultMap` to read by name while write parameters still use an ordinal handler or custom code, data may be stored in a representation the read side cannot interpret.

| Selection Scope | What to Check |
|---|---|
| Config enum default | Do specific registrations or local choices override it? |
| Handler for `OrderStatus` | Do all mappers using this enum share the same expectation? |
| Handler on result mapping | Which columns or projections use that configuration? |
| Handler on parameter mapping | How do INSERT, UPDATE, and search criteria write/bind values? |

## 13. EnumTypeHandler, Ordinal, and Stable Codes Are Different Contracts

| Strategy | Example Representation | Implications to Know |
|---|---|---|
| `EnumTypeHandler` | `PAID` | Constant name becomes the stored data |
| `EnumOrdinalTypeHandler` | Number by enum position | Reordering or inserting constants can change numeric meaning |
| Custom-code handler | E.g. `P` or `PAYMENT_DONE` | Requires code-conversion rules and unknown-value handling |

Changing the position of `PAID` in the enum declaration does not change `name()`. This is a useful property of name-based mapping.

However, renaming `PAID` to `SETTLED` changes the string read and written. Stability against reordering does not mean stability against every refactor.

If the system needs a storage code independent of Java constant names, it needs a dedicated code model and appropriate handler. Adding a `getCode()` getter to the enum does not make `EnumTypeHandler` switch to calling that getter.

## 14. Changing an Enum Is a Data Contract Change

### Adding a constant

Newer versions can read old names and add the new name. However, older versions unaware of the new constant may fail if they read data written by the newer version.

When multiple application versions run concurrently, coordinate read readiness before allowing writes of the new name. `CHECK` constraints, business rules, and other data consumers must also be reviewed alongside the change.

### Renaming a constant

Renaming `CREATED` to `NEW` in Java does not update rows containing `CREATED`. An IDE refactor in source code is not a data migration.

A rollout path may require:

1. Designing a read-compatibility phase handling both old and new representations if rolling deployment is required.
2. Updating constraints and write paths as planned.
3. Migrating stored data.
4. Checking consumers still reading old names before ending the compatibility phase.

If two different names must simultaneously map to the same status, default `name()`/`valueOf` rules may be insufficient; an intentional conversion strategy is needed.

### Removing a constant

Removing `CANCELLED` in Java while the table still contains `CANCELLED` rows turns those into unknown values for the new version. Resolve historical data and semantics before dropping read support.

### Changing display labels

Changing `"Đã thanh toán"` to another label does not alter the string `PAID` as long as the handler still uses `name()`. No status data migration is needed merely because a UI label changes.

## 15. Note When Parameters Are No Longer Typed Enums

With the `OrderRecord` bean, the `status` getter has type `OrderStatus`. A raw map, however, might contain:

```java
map.put("status", "PAID");
```

That value is a `String`, not `OrderStatus.PAID`. Do not assume MyBatis automatically treats every string matching an enum name as an enum instance before binding.

Convert input data to the proper Java type at the service boundary and handle invalid code errors there. If a mapper uses a map for a specific reason, the value type, `javaType`, and handler must all be compatible.

Forcing `javaType` to an enum in XML does not turn an arbitrary `String` into a valid business enum across every execution path. Declaring a type that disagrees with the actual runtime value can even cause assignment or type-conversion errors.

## 16. Native Enum Columns Must Be Evaluated Separately

The lesson's example uses `VARCHAR`, so the enum string goes through standard character binding.

A database's native enum type can have its own type name, casting rules, and JDBC mechanism. Just because a native enum label is also `PAID` does not mean the same `VARCHAR` placeholder is always accepted by the database in every assignment or comparison.

When choosing a native type, evaluate SQL, the JDBC driver, and the appropriate handler or cast. Do not copy a `VARCHAR` example and conclude that every column with "enum" in its name uses the same configuration unchanged.

Annotations from another persistence technology do not determine MyBatis's `TypeHandler` either. The actual contract lies in the active MyBatis mappers and configuration.

## 17. Common Pitfalls

| Symptom | What to Check |
|---|---|
| Table stores `PAID` yet logs print Vietnamese label | Logging calls `toString` while the handler writes `name()` |
| Reading string `paid` fails | Does the value match the exact enum name and casing? |
| Reading name with whitespace fails | Does data need normalization before using a strict handler? |
| Added `UNKNOWN` yet unfamiliar codes still fail | Are you expecting a fallback branch that `EnumTypeHandler` does not provide? |
| Write succeeds yet read-back fails | Do both directions use the same name/ordinal/custom-code representation? |
| Changed UI label and thought data had to migrate | Are you confusing `label` or `toString` with `name()`? |
| Renamed constant and old data fails to read | Missing migration or compatibility strategy |
| Handler not selected as expected | Actual Java type, `defaultEnumTypeHandler`, and local registrations |
| NULL treated as `CREATED` | Is there a default initialization or app rule outside the handler? |
| Condition `status` equals NULL finds no rows | Does SQL use equality instead of `IS NULL` for that branch? |

When diagnosing, reconcile the actual string in the column, the target enum class, and the handler actually applied. A property named `status` may have different types or rules across different mappers.

## 18. Practice Exercises

Using the lesson's schema and mapper:

1. Insert a `PAID` order, read it back in a new session, and compare `name()`, `label`, `toString`, and the string stored in the table.
2. Read the record with NULL `status`, distinguishing an object with a NULL property from having no record matching the ID.
3. Query for `PAID` orders and NULL-status orders using `findByStatus`; explain why the SQL branches differ.
4. Override the enum's label or `toString` and verify which part of the storage contract remains unchanged.
5. In a separate practice dataset allowing legacy values, analyze a misspelled or differently cased string and the resulting read failure path.
6. Compare reordering constants versus renaming constants when using `name()`-based mapping.
7. Design a configuration where only one enum uses `EnumTypeHandler` while the application uses a different default, ensuring parameter and result mappings stay consistent.
8. Draft a plan for adding a new status when old and new versions can concurrently read the table during rollout.

`EnumTypeHandler` fits when Java constant names are chosen as a stable storage representation and data strictly adheres to those names. When Java types, character columns, handler configuration, and enum evolution lifecycles follow a single contract, MyBatis converts enums across JDBC cleanly and consistently.
