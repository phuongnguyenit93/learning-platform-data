# Structure and Element Order in mybatis-config.xml

## 1. The Role of Configuration in MyBatis

The MYBATIS module focuses on writing SQL explicitly in Java applications while consistently mapping parameters and results to Java objects. Before executing SQL, MyBatis needs to know general policies, the Java types used, data conversion rules, connection sources, and the Mappers to load.

`mybatis-config.xml` is the central configuration document commonly used to declare this information. This lesson belongs to the **Configuration** chapter and focuses on document structure, valid element ordering, and the dependency relationships between sections. Mechanisms such as TypeHandler, cache, batch, and Spring Boot integration appear at the configuration-role level to clarify where each belongs.

The filename `mybatis-config.xml` is a common convention. With MyBatis core, the application still has to select the resource and pass it into `SqlSessionFactory` creation; the filename does not automatically trigger a configuration discovery mechanism.

After this lesson, you will be able to:

- Write XML configuration with the correct root element and valid element order.
- Distinguish application-context required sections from optional sections in the XML structure.
- Identify where to place properties, settings, aliases, handlers, environments, and Mappers.
- Recognize why syntactically well-formed XML can still be invalid for MyBatis.
- Explain the differences between plain Java configuration and Spring-managed configuration.

## 2. Document Skeleton and Overall Order

### 2.1. Root Element and DTD Declaration

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <!-- Configuration sections are placed here in the exact required order. -->
</configuration>
```

`configuration` is the root element of the central configuration. Mapper XML files use the `mapper` root element and a separate Mapper DTD; do not place an entire Mapper document inside `configuration`.

MyBatis includes a mechanism to resolve known MyBatis DTDs from resources bundled with the library. Do not interpret the DTD URL as requiring the application to access the network on every startup. However, arbitrarily modifying the DTD identifier or using an external parser may produce different behavior.

### 2.2. Valid Order of Top-Level Sections

| Order | Element | Primary Role |
| --- | --- | --- |
| 1 | `properties` | Provides configuration substitution variables |
| 2 | `settings` | Configures MyBatis runtime behavior |
| 3 | `typeAliases` | Defines short names for Java types |
| 4 | `typeHandlers` | Registers Java/JDBC conversions |
| 5 | `objectFactory` | Customizes object instantiation |
| 6 | `objectWrapperFactory` | Customizes wrapper classes for property access |
| 7 | `reflectorFactory` | Customizes reflection metadata provision |
| 8 | `plugins` | Registers interceptors at supported extension points |
| 9 | `environments` | Declares data environments for core configuration |
| 10 | `databaseIdProvider` | Identifies the database vendor to select SQL variants |
| 11 | `mappers` | Registers Mappers and statement resources |

These top-level sections are optional in the overall structure, but any section present must appear in its exact relative position. Each section may appear at most once at the root level; to declare multiple settings or Mappers, place multiple child elements inside the same container element.

For example, a configuration containing only `settings`, `environments`, and `mappers` is completely normal. There is no need to insert empty elements for unused mechanisms.

“Optional in XML” does not mean “every application will work if it is omitted.” A core configuration might parse without enough data source details to open a session; a Spring configuration might receive its DataSource from elsewhere. Sufficiency depends on how the application bootstraps.

### 2.3. Document Order Is Not the Entire Internal Execution Schedule

The table above represents the valid order of elements in the document. Do not infer that every operation inside the parser happens strictly line-by-line in XML order. The parser may read certain settings ahead of time or finalize references after dependent resources are loaded.

From a design perspective, the key relationships remain clear: properties must be ready to substitute placeholders; aliases and handlers support mapping analysis; the database ID must be determined before selecting vendor-specific statements; and Mappers combine the prepared information.

## 3. Properties: Providing Configuration Values

### 3.1. Direct Declaration and Reading Resources

```xml
<properties resource="db.properties">
  <property name="db.username" value="local_user"/>
</properties>
```

A `db.properties` file on the classpath might contain:

```properties
db.url=jdbc:postgresql://localhost:5432/shop
db.username=shop_app
db.password=replace_with_local_password
```

These values are then used in subsequent sections:

```xml
<property name="url" value="${db.url}"/>
```

Names such as `db.url` are application conventions. They are not MyBatis settings. By contrast, the `url` property name inside DataSource is an attribute understood by the corresponding DataSource factory.

`resource` is a classpath resource name, such as `config/db.properties`. It is not automatically relative to the directory containing `mybatis-config.xml`. You can use `url` to point to a URL-based source, but do not configure both `resource` and `url` in the same `properties` section.

### 3.2. Value Precedence Order

When the same key exists in multiple sources, the application order from lowest to highest precedence is:

1. Child `property` elements declared directly.
2. The file specified by `resource` or `url`.
3. The `Properties` object passed from the application into the builder.

If the key `db.username` appears in all three places, the value passed into the builder takes precedence. This is how external configuration is injected during bootstrap without creating three nearly identical XML files for three environments.

MyBatis core does not automatically treat `${DB_PASSWORD}` as an instruction to read an OS environment variable. The application must supply the value through the chosen mechanism. Do not put real credentials in example code or log all properties during diagnostics.

### 3.3. Distinguishing from SQL Parameters

`${db.url}` in configuration performs value substitution at initialization time. `#{id}` in a Mapper performs parameter binding for each SQL invocation.

In a Mapper, `${...}` can also perform string substitution, but it does not have the value-binding properties of a `PreparedStatement`. Do not pass user input directly into SQL via string substitution.

## 4. Settings: Configuring Behavior

```xml
<settings>
  <setting name="mapUnderscoreToCamelCase" value="true"/>
  <setting name="defaultStatementTimeout" value="10"/>
  <setting name="defaultExecutorType" value="SIMPLE"/>
  <setting name="cacheEnabled" value="true"/>
</settings>
```

The meanings of these settings:

| Setting | Role | Limitations to Understand |
| --- | --- | --- |
| `mapUnderscoreToCamelCase` | Supports automatic mapping of column names like `total_amount` to `totalAmount` | Does not infer table names or generate SQL |
| `defaultStatementTimeout` | Default timeout for statements, in seconds | Individual statements may override; JDBC and transactions also affect behavior |
| `defaultExecutorType` | Selects the default executor | Using `BATCH` requires understanding flush timing and update results |
| `cacheEnabled` | Controls use of configured second-level caches | Does not automatically create namespace caches, nor toggle local cache |

Setting names must match the MyBatis configuration API; do not use `settings` as an arbitrary key-value store. For example, `databaseUrl` is not a setting to replace the DataSource URL. The parser may report an error when encountering an invalid setting name.

There is no need to redeclare every default value. Only specify decisions meaningful to your application, and document the reason if a setting alters resource or transaction management.

## 5. Type Aliases: Short Names for Java Types

```xml
<typeAliases>
  <typeAlias alias="OrderRow"
             type="example.mybatis.domain.OrderRow"/>
  <typeAlias alias="OrderStatus"
             type="example.mybatis.domain.OrderStatus"/>
</typeAliases>
```

With this, a Mapper can write `type="OrderRow"` instead of the fully qualified class name. An alias only identifies a Java type; it does not change namespaces, table names, column names, or statement IDs.

You can also register by package:

```xml
<typeAliases>
  <package name="example.mybatis.domain"/>
</typeAliases>
```

This is an alternative to the explicit declaration above. When multiple packages contain classes with the same simple name, control alias conflicts using explicit aliases or fully qualified class names where appropriate.

Do not confuse the three kinds of package scans:

- `typeAliases/package` scans types to register aliases.
- `typeHandlers/package` serves handlers.
- `mappers/package` serves Mapper interfaces.

They share the element name `package`, but the registered targets differ according to the enclosing container.

## 6. Type Handlers: Converting Between Java and JDBC

```xml
<typeHandlers>
  <typeHandler javaType="OrderStatus"
               jdbcType="VARCHAR"
               handler="org.apache.ibatis.type.EnumTypeHandler"/>
</typeHandlers>
```

This snippet uses the `OrderStatus` alias declared in the previous section. `EnumTypeHandler` writes the enum constant name and reads that name to determine the corresponding enum value. For example, database value `PAID` corresponds to `OrderStatus.PAID`; this is not ordinal-based enum mapping.

MyBatis already includes default enum support; explicit registration here illustrates how position, Java type, and JDBC type are linked. You do not need to write custom handlers for every enum if the built-in mechanism is suitable.

When using a custom business handler, that class must be on the classpath and satisfy MyBatis instantiation and contract requirements. Putting a class name in XML does not generate a missing implementation.

Do not confuse a TypeHandler with a result map. A result map selects properties/columns and object structure; a handler handles value conversion between Java and JDBC. The two mechanisms work together, not as replacements for each other.

## 7. Factories for Objects and Reflection Metadata

These three sections are intended for specialized extension needs. For standard JavaBeans, the defaults are usually sufficient.

### 7.1. objectFactory

`ObjectFactory` is responsible for instantiating objects when MyBatis needs to materialize results. An explicit declaration of the default implementation looks like:

```xml
<objectFactory type="org.apache.ibatis.reflection.factory.DefaultObjectFactory"/>
```

This is not a factory for opening sessions or creating connections. To support special instantiation policies, an application can provide a suitable implementation; adding a factory does not automatically solve all constructor or mapping errors.

### 7.2. objectWrapperFactory

```xml
<objectWrapperFactory
    type="org.apache.ibatis.reflection.wrapper.DefaultObjectWrapperFactory"/>
```

This component allows supplying a custom wrapper for an object's property-access model. It is not a switch that automatically converts arbitrary objects to maps or JSON.

### 7.3. reflectorFactory

```xml
<reflectorFactory
    type="org.apache.ibatis.reflection.DefaultReflectorFactory"/>
```

`ReflectorFactory` provides reflection metadata about Java types for the property-access mechanism. It is not directly involved in selecting a DataSource or altering SQL syntax.

The three examples above illustrate optional declarations. They do not need to be added to configuration just to repeat defaults. If used together, preserve the exact order `objectFactory`, `objectWrapperFactory`, `reflectorFactory` and place them before `plugins`.

## 8. Plugins: Registering Interceptors

```xml
<plugins>
  <plugin interceptor="example.mybatis.plugin.SlowQueryInterceptor">
    <property name="thresholdMillis" value="200"/>
  </plugin>
</plugins>
```

`SlowQueryInterceptor` in this snippet is an illustrative application-provided implementation name, not a built-in MyBatis class. To use it, there must be a class implementing `Interceptor`, declaring valid interception points, and handling the corresponding `thresholdMillis` property. If that class does not exist yet, do not add this snippet to a runnable configuration.

Plugins can intercept supported methods of `Executor`, `StatementHandler`, `ParameterHandler`, and `ResultSetHandler`. They are not a mechanism for arbitrarily intercepting any Java method in the application.

The registration order of multiple plugins can affect how proxies wrap each other. Do not assume a plugin listed first will always execute first at every point; examine the interception points and how `proceed()` is called along the chain. For new configurations, add only plugins that are genuinely needed.

`plugins` appears before `environments` in document structure. However, this position does not mean a plugin owns or selects the DataSource.

## 9. Environments: Data Sources and Transactions

```xml
<environments default="local">
  <environment id="local">
    <transactionManager type="JDBC"/>
    <dataSource type="POOLED">
      <property name="driver" value="${db.driver}"/>
      <property name="url" value="${db.url}"/>
      <property name="username" value="${db.username}"/>
      <property name="password" value="${db.password}"/>
    </dataSource>
  </environment>
</environments>
```

An `environment` combines transaction management configuration and a data source. In this XML structure, `transactionManager` is placed before `dataSource`.

| Declaration | Meaning in Plain Java Example |
| --- | --- |
| `default="local"` | ID selected when the application does not pass an explicit environment |
| `environment id="local"` | Environment identifier, not the database name |
| `transactionManager type="JDBC"` | Uses JDBC-based transaction management |
| `dataSource type="POOLED"` | Uses MyBatis's built-in pooled connection source |

`JDBC`, `POOLED`, `UNPOOLED`, and `MANAGED` are common aliases in their respective positions; not every alias can be placed in every `type` attribute.

You can declare multiple environments and pass an ID to the builder:

```java
SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(input, "test", overrides);
```

This call requires an environment with ID `test` to actually exist. It does not fall back to `local` when the ID is wrong. Depending on the configuration path, a missing usable environment error might only surface when opening a session; do not rely solely on `build(...)` returning to conclude the right environment was selected.

A typical core factory uses the environment chosen during the build call. `openSession()` does not automatically rotate through all environments in the XML. Multiple independent data sources require corresponding factory and routing designs.

Creating a DataSource does not always mean a connection has been tested. Some components may need an early connection; `databaseIdProvider` is an important example next.

## 10. DatabaseIdProvider: Identifying the Database Vendor

```xml
<databaseIdProvider type="DB_VENDOR">
  <property name="PostgreSQL" value="postgresql"/>
  <property name="MySQL" value="mysql"/>
</databaseIdProvider>
```

This declaration goes after `environments` and before `mappers`. The provider can retrieve database product information via JDBC metadata and map it to a label used in Mappers.

Example of two SQL variants:

```xml
<select id="findFirst" databaseId="postgresql" resultType="OrderRow">
  SELECT id, status, total_amount
  FROM purchase_order
  ORDER BY id
  LIMIT 1
</select>

<select id="findFirst" databaseId="mysql" resultType="OrderRow">
  SELECT id, status, total_amount
  FROM purchase_order
  ORDER BY id
  LIMIT 1
</select>
```

The two SQL statements are intentionally similar to demonstrate the label-selection mechanism. In real applications, variants usually accommodate syntax or feature differences across database vendors. They still belong to the same namespace and must follow statement selection rules by database ID.

`databaseId` does not replace environment: environment determines the DataSource/transaction setup, while database ID helps choose statement variants within that configuration.

The provider may need to open a connection right at bootstrap to read metadata. Therefore, adding it can cause connection errors to surface earlier than in a configuration that does not need a connection during factory creation. Do not add a provider just for labeling if the application does not need vendor-based SQL selection.

## 11. Mappers: Loading Contracts and Statements

```xml
<mappers>
  <mapper resource="mapper/OrderMapper.xml"/>
</mappers>
```

`mappers` is the final section in the overall configuration order. Mappers need the prepared aliases, handlers, settings, and database ID to construct statement and mapping metadata.

The primary registration methods include:

| Method | Example | Distinction to Note |
| --- | --- | --- |
| Classpath resource | `<mapper resource="mapper/OrderMapper.xml"/>` | Loads XML by resource name |
| URL | `<mapper url="file:///opt/shop/mapper/OrderMapper.xml"/>` | Loads by URL; use only when deployment paths are managed |
| Interface | `<mapper class="example.mybatis.mapper.OrderMapper"/>` | Registers interface; XML in the same package may be located by convention |
| Package | `<package name="example.mybatis.mapper"/>` | Scans Mapper interfaces; not a wildcard glob for all XML in resources |

Each `mapper` element chooses one appropriate source specifier; do not specify `resource`, `url`, and `class` simultaneously as fallbacks.

In MyBatis core, `resource="mapper/**/*.xml"` does not automatically expand wildcards, and the `classpath:` prefix is not interpreted like Spring Resource mechanisms. When using `resource`, list exact names.

Do not load the same XML set through overlapping paths or keep duplicates sharing the same namespace/statement ID. Loaded-resource tracking is not a substitute for clear registration conventions.

## 12. Self-Contained Plain Java Example

This example uses only the necessary sections, omitting custom plugins or a database ID provider. The application requires MyBatis, a PostgreSQL JDBC driver, and a prepared database. The files below are the resources of the illustrative application.

### 12.1. Resource Structure

```text
src/main/java/
└── example/mybatis/
    ├── Bootstrap.java
    ├── domain/
    │   ├── OrderRow.java
    │   └── OrderStatus.java
    └── mapper/
        └── OrderMapper.java

src/main/resources/
├── mybatis-config.xml
├── db.properties
└── mapper/
    └── OrderMapper.xml
```

`db.properties` has the content shown in Section 3, with the URL, account, and password for the learner's environment.

### 12.2. Complete mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties resource="db.properties">
    <property name="db.driver" value="org.postgresql.Driver"/>
  </properties>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="defaultStatementTimeout" value="10"/>
  </settings>

  <typeAliases>
    <typeAlias alias="OrderRow"
               type="example.mybatis.domain.OrderRow"/>
    <typeAlias alias="OrderStatus"
               type="example.mybatis.domain.OrderStatus"/>
  </typeAliases>

  <typeHandlers>
    <typeHandler javaType="OrderStatus"
                 jdbcType="VARCHAR"
                 handler="org.apache.ibatis.type.EnumTypeHandler"/>
  </typeHandlers>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="${db.driver}"/>
        <property name="url" value="${db.url}"/>
        <property name="username" value="${db.username}"/>
        <property name="password" value="${db.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/OrderMapper.xml"/>
  </mappers>
</configuration>
```

The configuration omits factories, plugins, and the database ID provider. Blank lines between sections are for readability, not placeholders for empty elements. If adding `databaseIdProvider`, place it between `environments` and `mappers`.

### 12.3. Java Types and Mapper Interface

```java
package example.mybatis.domain;

public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

```java
package example.mybatis.domain;

import java.math.BigDecimal;

public class OrderRow {
    private Long id;
    private OrderStatus status;
    private BigDecimal totalAmount;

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

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

```java
package example.mybatis.mapper;

import example.mybatis.domain.OrderRow;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderRow findById(@Param("id") long id);
}
```

### 12.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.mapper.OrderMapper">
  <resultMap id="orderRowMap" type="OrderRow">
    <id property="id" column="id"/>
    <result property="status" column="status"
            javaType="OrderStatus" jdbcType="VARCHAR"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findById" resultMap="orderRowMap">
    SELECT id, status, total_amount
    FROM purchase_order
    WHERE id = #{id,jdbcType=BIGINT}
  </select>
</mapper>
```

The `status` data must match enum constant names when using `EnumTypeHandler`. Successful alias resolution does not guarantee every value in the database is valid for the enum.

### 12.5. Bootstrap and Query Execution

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import example.mybatis.domain.OrderRow;
import example.mybatis.mapper.OrderMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Bootstrap {
    private Bootstrap() {
    }

    public static SqlSessionFactory createFactory(Properties overrides)
            throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "local", overrides);
        }
    }

    public static void main(String[] args) throws IOException {
        Properties overrides = new Properties();
        SqlSessionFactory factory = createFactory(overrides);

        try (SqlSession session = factory.openSession()) {
            OrderRow order = session.getMapper(OrderMapper.class)
                    .findById(1L);
            System.out.println(order == null ? "Not found" : order.getStatus());
        }
    }
}
```

To observe property overrides, you can set `overrides.setProperty("db.url", "...")` before calling `createFactory`. The replacement string must be a real URL for the active environment; do not put `...` into a runnable configuration.

Corresponding table:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO purchase_order (id, status, total_amount)
VALUES (1, 'PAID', 250000.00);
```

The factory is created once for the configuration and reused; a session is scoped to a unit of work and always closed. With `POOLED`, the application also needs to manage closing the pool on shutdown. The `SqlSessionFactory` interface does not have a generic `close()` method to automatically manage the lifecycle of all DataSource types.

## 13. Common Ordering and Structural Errors

### 13.1. Well-Formed XML in the Wrong Order

```xml
<configuration>
  <mappers>
    <mapper resource="mapper/OrderMapper.xml"/>
  </mappers>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>
</configuration>
```

The snippet above has balanced opening/closing tags, but violates configuration order: `settings` must come before `mappers`. Swapping the two sections fixes the structure; adding aliases or changing URLs will not resolve this error.

### 13.2. Repeating Container Elements

```xml
<configuration>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>
  <settings>
    <setting name="defaultStatementTimeout" value="10"/>
  </settings>
</configuration>
```

Combine the two `setting` elements into a single `settings` element. The same rule applies to grouping multiple Mappers into one `mappers` element.

### 13.3. Placing Properly Named Elements in the Wrong Container

`property` inside `properties`, `dataSource`, or `plugin` has different contexts. Declaring a key under `properties` only creates a configuration variable; it does not automatically invoke a setter on the DataSource if the DataSource section does not reference it.

Do not place `<select>` directly inside `<configuration>` or `<settings>` inside `<mapper>`. The two document types have separate schemas and responsibilities.

### 13.4. Diagnostic Triage Table

| Symptom | Error Class to Inspect | Checkpoint |
| --- | --- | --- |
| Parser reports invalid `configuration` content | XML order/elements | Compare against top-level order and occurrence limits |
| Unrecognized setting | Setting name | Check spelling, placement, and API version in use |
| Alias cannot be resolved | Type registry | Verify class is on classpath and alias is registered properly |
| Handler or plugin cannot be instantiated | Extension implementation | Check class name, contract, and instantiation requirements |
| Cannot read properties or Mapper | Resource | Verify classpath resource name and packaging |
| No usable environment | Environment selection | Check requested ID, environments, and actual data source |
| Startup fails when provider is present | Database identification | Connection and JDBC metadata required early |
| Mapper interface exists but statement missing | Statement registration | Check namespace, ID, resource, and active factory |
| Query fails after successful build | Execution | Check driver, SQL, schema, permissions, and data mapping |

MyBatis may wrap underlying causes in a persistence-layer exception. Read the entire cause chain and the resource name being parsed; do not look only at the outermost message.

## 14. Distinguishing XML Structure from Spring Boot Configuration

In MyBatis-Spring integration, the factory is typically built with a Spring-managed DataSource and transaction mechanism. `SqlSessionFactoryBean` can accept a MyBatis configuration file while coordinating components from the container.

Therefore, `mybatis-config.xml` for a Spring application may contain only settings, aliases, or handlers. Do not add `environments` just because you saw it in plain Java examples; the runtime environment can be established by the integration mechanism.

Example of selecting resources via starter properties:

```properties
mybatis.config-location=classpath:mybatis-config.xml
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

`classpath:` and the `classpath*:` pattern here are handled by Spring's resource mechanism. Do not copy that syntax verbatim into MyBatis core's `resource` attribute.

When XML files are already selected via `mapper-locations`, avoid overlapping listings of the same resource set in `<mappers>`. Scanning Mapper interfaces and loading XML are two related but distinct concerns; ensure both contracts and statements go into the right factory.

If using `config-location`, place settings in the chosen configuration source and avoid overlapping settings with `mybatis.configuration.*` while assuming they merge arbitrarily. The integration contract determines how configuration sources are accepted.

Element ordering within a `configuration` file still matters regardless of whether the file is opened by core or a framework. Spring managing the DataSource does not turn the XML structure into an unordered bag of elements.

## 15. Verifying Configuration After Bootstrap

In a plain Java application requiring an environment, you can inspect metadata without logging sensitive values:

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

if (configuration.getEnvironment() == null) {
    throw new IllegalStateException("No environment configured for core setup");
}

System.out.println(configuration.getEnvironment().getId());
System.out.println(configuration.isMapUnderscoreToCamelCase());
System.out.println(configuration.getDefaultStatementTimeout());
System.out.println(configuration.hasMapper(OrderMapper.class));
System.out.println(configuration.hasStatement(
        "example.mybatis.mapper.OrderMapper.findById"));
```

These checks verify the assembled configuration, not every SQL statement or dataset. Distinguish three levels:

1. **Resource readable:** the XML stream/config is found.
2. **Metadata built:** structure, classes, and required references are processed sufficiently to use the configuration.
3. **Representative query executable:** connection, SQL, and mapping work for a concrete case.

Do not replace these checks by catching exceptions and returning a `null` factory or session. For required components, bootstrap errors should preserve context so the application does not accept work in an under-configured state.

Once the factory is published for concurrent use across threads, treat configuration as immutable by design. Exposing access to `Configuration` via API does not mean you should add aliases, plugins, or Mappers arbitrarily while requests are running.

## 16. Practice Exercises

1. Rewrite the complete configuration from the example using only the sections truly needed. Number the relative positions according to the structure table without adding numbering elements to the XML.
2. Swap `settings` and `mappers` in a test copy to observe the structural error, then restore the order.
3. Provide the same `db.username` key across all three properties sources. Explain which source takes precedence without logging passwords or all properties.
4. Replace `OrderRow` in the Mapper with its fully qualified class name and remove the corresponding alias. Identify what changes and what stays the same regarding namespace and SQL.
5. Keep the enum handler and test a status value that does not exist in the enum on a test database. Distinguish successful configuration parsing from data conversion failure when reading results.
6. Add `databaseIdProvider` in the right position. Observe why this configuration may require a connection immediately at initialization.
7. Explain which sections are simplified when moving from plain Java to an application with Spring-managed DataSource and transactions.

Your solution should identify which section each declaration belongs to, where that section sits in the overall structure, and which component consumes the information after the factory is created. This is the foundation for configuring Mappers, dynamic SQL, cache, batch, and intentional transactions.