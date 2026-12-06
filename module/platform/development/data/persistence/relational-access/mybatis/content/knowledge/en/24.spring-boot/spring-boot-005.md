# Registering Type Alias and TypeHandler Packages

In a Spring Boot application using the MyBatis starter, `type-aliases-package` and `type-handlers-package` register classes from Java packages into MyBatis configuration. Despite their similar names, the two settings serve distinct roles: type aliases provide short names for Java types, while `TypeHandler`s convert data between Java and JDBC.

Proper package registration makes Mapper XML readable and data type mapping consistent. However, scanning a class is not enough to guarantee it is used properly: aliases must not collide, and handlers must have a Java type/JDBC type contract matching the actual statements.

## 1. Distinguishing the Two Mechanisms

| Mechanism | Question answered | Example |
|---|---|---|
| Type alias | Which short name represents this Java class? | `orderRow` represents `example.order.model.OrderRow` |
| TypeHandler | How to convert a Java value to JDBC and read it back? | `OrderStatus.PAID` is stored as string `P` |

Example:

```xml
<select id="findById" resultType="orderRow">
    SELECT id, status_code
    FROM purchase_order
    WHERE id = #{id}
</select>
```

`orderRow` is only a way of naming the result class. An alias does not automatically convert column `status_code` into an enum by business code. Column-to-property mapping and value conversion still require appropriate configuration.

Similarly, a `TypeHandler` does not register a Mapper as a Spring bean and does not determine which packages `@MapperScan` scans.

## 2. Package Configuration in application.yml

With the appropriate auto-configuration of the MyBatis Spring Boot starter:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
  type-aliases-package: example.order.model
  type-handlers-package: example.order.persistence.handler
```

These values contain Java packages, not XML file paths or filename patterns:

```text
type-aliases-package  --> example.order.model
type-handlers-package --> example.order.persistence.handler
mapper-locations     --> classpath*:mapper/**/*.xml
```

If there are multiple packages, declare a comma-separated list per the corresponding configuration mechanism:

```yaml
mybatis:
  type-aliases-package: example.order.model,example.catalog.model
  type-handlers-package: example.order.persistence.handler,example.common.mybatis
```

Keep scan scopes narrow. Scanning the application's entire root package increases the risk of alias name collisions and accidentally registering handlers not meant for the active factory.

These properties are applied by the starter when it builds the factory via auto-configuration. If the application creates `SqlSessionFactory` manually, configure the corresponding packages or registries on that factory itself; do not assume YAML is applied to every manual factory.

## 3. Default Aliases and @Alias

When a class is registered via package scanning, MyBatis normally uses its simple class name as the alias unless `@Alias` specifies another name.

```java
package example.order.model;

public class OrderRow {
    private Long id;
    private OrderStatus status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
```

Mappers can reference `orderRow`. MyBatis's alias registry is case-insensitive during lookup; therefore, `OrderRow` and `orderrow` should not be designed as two distinct aliases.

For a more stable, explicit name, use `@Alias`:

```java
package example.order.model;

import org.apache.ibatis.type.Alias;

@Alias("orderSnapshot")
public class OrderRow {
    // Model properties and accessors.
}
```

This is an alternative naming option for the class above, not a second identically named class to add to the project. Once this alias is chosen, XML can use `type="orderSnapshot"` or `resultType="orderSnapshot"`.

`@Alias` is MyBatis metadata. It does not turn the model into a Spring bean and does not require `@Component` on the model.

## 4. Alias Collisions and Scope Limits

Suppose two packages both have `UserRow`:

```text
example.customer.model.UserRow
example.admin.model.UserRow
```

If both are registered under their simple names, both claim the alias `UserRow`. MyBatis does not treat one alias as representing two distinct classes; configuration can fail on collision.

Clear ways to handle this include:

- Assigning distinct `@Alias` names, such as `customerUserRow` and `adminUserRow`.
- Narrowing scanned packages per factory.
- Using fully qualified class names where ambiguity must be avoided.

In projects that share a common base type for persistence models, `type-aliases-super-type` can restrict eligible types during scanning. Use it only when the project genuinely follows such an inheritance convention; do not create inheritance hierarchies solely to shorten XML.

Aliases are not mandatory. Using fully qualified names remains valid and is often helpful when reading a configuration spanning multiple data domains.

## 5. TypeHandler Example for an Enum Stored by Code in the Database

Suppose business logic uses an enum while the `status_code` column stores a short code:

| Java value | VARCHAR value |
|---|---|
| `OrderStatus.NEW` | `N` |
| `OrderStatus.PAID` | `P` |
| `OrderStatus.CANCELLED` | `C` |

Enum:

```java
package example.order.model;

public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String databaseCode;

    OrderStatus(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }

    public static OrderStatus fromDatabaseCode(String code) {
        for (OrderStatus status : values()) {
            if (status.databaseCode.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Invalid status code: " + code);
    }
}
```

If using only the default enum handling without appropriate conversion configuration, do not expect MyBatis to automatically know that `PAID` corresponds to `"P"`. An explicit conversion contract is required.

## 6. Implementing and Registering the Handler

Place the class under the package declared in `type-handlers-package`:

```java
package example.order.persistence.handler;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import example.order.model.OrderStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class OrderStatusTypeHandler extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(PreparedStatement statement,
                                    int index,
                                    OrderStatus parameter,
                                    JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet,
                                          String columnName)
            throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet,
                                          int columnIndex)
            throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(CallableStatement statement,
                                          int columnIndex)
            throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String databaseCode) throws SQLException {
        if (databaseCode == null) {
            return null;
        }
        try {
            return OrderStatus.fromDatabaseCode(databaseCode);
        } catch (IllegalArgumentException ex) {
            throw new SQLException("Failed to read order status code", ex);
        }
    }
}
```

The handler keeps encoding and decoding rules in one place. It maps SQL `NULL` to `null` and throws an error on codes outside the contract instead of silently turning them into another status.

The class holds no per-query or per-user state. Handlers are registered in configuration and reused across many calls, so do not store `Connection`, `ResultSet`, or currently read values in fields for reuse.

## 7. Meaning of MappedTypes and MappedJdbcTypes

`@MappedTypes(OrderStatus.class)` identifies the Java type served by the handler. `@MappedJdbcTypes(JdbcType.VARCHAR)` specifies the associated JDBC type.

When selecting a handler, MyBatis considers the Java type, JDBC type, and existing mapping configuration. Do not assume that once a handler is scanned, it automatically replaces every conversion in every statement.

### 7.1. includeNullJdbcType Is Not About SQL NULL Values

In the example, `includeNullJdbcType=true` registers the handler for cases where registry lookup has no JDBC type specified. This can occur when result mapping knows the Java type without an explicit JDBC type.

It is not a flag telling MyBatis to turn a `null` value into the string `"NULL"`, nor is it how nullable columns are enabled.

When a Java parameter is `null`, JDBC binding also involves the JDBC type declared by the statement and MyBatis/driver null handling. For nullable parameters, writing `jdbcType` explicitly usually makes the contract clearer:

```xml
#{status,jdbcType=VARCHAR}
```

### 7.2. Multiple Handlers for the Same Type Require Explicit Intent

If an enum is stored differently across two columns, registering two general handlers for the same Java/JDBC type produces unpredictable selection or config-order dependence.

You can specify the handler explicitly at each mapping when multiple representations truly exist. This lets SQL readers see exactly which rule a column uses.

## 8. Usage in Mapper XML

With model `OrderRow` registered under its default alias and the handler in the registry:

```xml
<mapper namespace="example.order.persistence.mapper.OrderMapper">

    <resultMap id="orderMap" type="orderRow">
        <id property="id" column="id"/>
        <result property="status"
                column="status_code"
                javaType="example.order.model.OrderStatus"
                jdbcType="VARCHAR"/>
    </resultMap>

    <select id="findById" resultMap="orderMap">
        SELECT id, status_code
        FROM purchase_order
        WHERE id = #{id}
    </select>

    <insert id="insert" parameterType="orderRow">
        INSERT INTO purchase_order (id, status_code)
        VALUES (#{id}, #{status,jdbcType=VARCHAR})
    </insert>

</mapper>
```

Corresponding interface:

```java
package example.order.persistence.mapper;

import example.order.model.OrderRow;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderRow findById(@Param("id") long id);

    int insert(OrderRow order);
}
```

For `OrderStatus.PAID`, the handler writes `"P"`. When reading `status_code='P'`, the handler returns `OrderStatus.PAID` for the `status` property.

To specify the handler explicitly at a single site:

```xml
<result property="status"
        column="status_code"
        typeHandler="example.order.persistence.handler.OrderStatusTypeHandler"/>
```

```xml
#{status,jdbcType=VARCHAR,typeHandler=example.order.persistence.handler.OrderStatusTypeHandler}
```

These are alternative forms for their respective mappings, not a requirement to repeat both on the same property. Using the fully qualified name for the handler also distinguishes it from result model aliases.

## 9. Package Scanning Does Not Mean Spring Dependency Injection

When MyBatis instantiates a handler discovered by package scanning, do not assume that object passed through the full Spring bean lifecycle. An `@Autowired` field or a constructor needing external services may not be processed as in a normal Spring bean.

For pure data-conversion handlers, keeping the implementation simple and free of service dependencies is usually the easiest approach to control.

If a handler genuinely needs to be created by Spring, the starter has mechanisms to integrate matching `TypeHandler` beans. When using that approach, define one registration owner clearly and avoid re-scanning the same class via another path that could create multiple instances or unintentional overrides.

In manual factory configuration, a `TypeHandler` being a Spring bean does not prove it was added to every factory's registry. The factory creation code must register the desired handlers.

## 10. Multiple SqlSessionFactories

Each factory has its own MyBatis configuration and registries. An alias or handler registered on factory A does not automatically appear in factory B.

For instance, a factory reading sales data and a factory reading reports may require different handler packages. When creating each factory manually, configure packages or handlers explicitly for each.

Do not treat a global package property as a guarantee that all data sources in the application share the same registry. First, verify which factory a Mapper uses via scan and template configuration.

## 11. Inspecting the Actual Registry

You can inspect the configuration of the factory serving a Mapper:

```java
Configuration configuration = sqlSessionFactory.getConfiguration();

Class<?> orderType = configuration.getTypeAliasRegistry()
        .resolveAlias("orderRow");

TypeHandler<OrderStatus> handler = configuration.getTypeHandlerRegistry()
        .getTypeHandler(OrderStatus.class, JdbcType.VARCHAR);

System.out.println(orderType.getName());
System.out.println(handler == null ? "No handler" : handler.getClass().getName());
```

`Configuration` here is `org.apache.ibatis.session.Configuration`, not Spring's configuration annotation. `TypeHandler` and `JdbcType` belong to `org.apache.ibatis.type`.

If using `@Alias("orderSnapshot")`, look up that chosen alias instead. Registry checks confirm registration, though they do not replace read/write tests because statements can still explicitly pick a different mapping or handler.

## 12. Verifying Bidirectional Conversion

An integration test should verify both JDBC data and Java objects:

| Scenario | Outcome to observe |
|---|---|
| Write `OrderStatus.NEW` | Column stores code `N`, not enum name `NEW` |
| Read code `P` | Property receives `OrderStatus.PAID` |
| Read SQL `NULL` when schema allows | Property receives `null` per contract |
| Read invalid code | Throws contextual error rather than silently converting to another status |
| Use alias in `resultMap` | Factory resolves the right model class |
| Multiple factories | Each Mapper uses the designated factory's registry |

When writing and then reading back via MyBatis, avoid letting the local cache mask the read query being observed. Read in a new session/transaction after writing completes, or inspect the column directly using an appropriate JDBC tool in the test.

Checking only that `insert` throws no exception is insufficient: a wrong handler can still write a SQL-valid string with the wrong business code. Inspect the actual stored value and the returned Java value.

## 13. Common Configuration Mistakes

| Symptom | What to check |
|---|---|
| Cannot resolve alias | Package name, `@Alias`, classpath, and actual factory |
| Alias already mapped error | Classes with same simple name or case-insensitive alias collision |
| Enum stored as name instead of code | Whether handler is registered and selected for the parameter |
| Write works but read fails | `resultMap`, Java type/JDBC type, and `getNullableResult` methods |
| Handler dependency field is null | Whether object was created by Spring or by MyBatis package scan |
| Only one data source works | Registry of each factory and corresponding Mapper scan |
| Adding YAML does not change behavior | Manual factory or another config source is in use |

Separate three questions when diagnosing: was the class found, was it registered into the right registry, and did the statement select it? Each step can succeed while the next step still fails.

## 14. Package Organization Principles

Keep aliased models in controllable scopes, place handlers in dedicated packages, and document each handler's conversion contract. Use aliases to keep XML readable, while keeping names distinct across data domains.

For `TypeHandler`s, prefer clear bidirectional rules and intentional handling of nulls and invalid data. After registering packages, verify with the real factory and real SQL to ensure configuration does not merely sit in YAML, but actually participates in the application's mapping path.