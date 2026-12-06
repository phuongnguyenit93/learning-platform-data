# Role of databaseIdProvider

`databaseIdProvider` helps MyBatis determine an ID representing the database that `SqlSessionFactory` is using. This ID allows the configuration to select the appropriate mapped statement when different database management systems require different SQL syntax.

This mechanism is useful when an application keeps the same Mapper interface while supporting multiple dialects. It does not automatically convert SQL and does not route each request to a different database; developers still must write the SQL variants and configure the data sources properly.

## 1. The Problem the Provider Solves

Suppose the same product page reading feature is needed, but two databases use different syntax:

```sql
-- A LIMIT/OFFSET form.
ORDER BY id
LIMIT :limit OFFSET :offset;
```

```sql
-- An OFFSET/FETCH form.
ORDER BY id
OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY;
```

The service does not necessarily need two interfaces like `MySqlProductMapper` and `SqlServerProductMapper` just because this syntax detail differs. It can keep a single `findPage` method and let the MyBatis configuration select the statement according to the factory's database ID.

```text
Mapper interface: ProductMapper.findPage(...)
    |
    +-- factory has databaseId=mysql     --> SQL for mysql
    +-- factory uses another ID          --> matching variant or default SQL
```

The provider supplies the basis for selection. It does not understand pagination business logic or automatically append the right clause to unwritten SQL.

## 2. When the Database ID Is Determined

In a typical integration setup, the database ID is determined when building `SqlSessionFactory`, before or during the loading of the related statements.

```text
Selected DataSource
    --> databaseIdProvider reads DB info
    --> sets databaseId in Configuration
    --> loads Mapper XML and selects statement variant
    --> factory serves Mapper calls
```

The built-in vendor provider uses JDBC metadata from the connection, specifically the database product name. Therefore, creating the factory may require obtaining a valid connection right at initialization time.

This is a factory configuration decision, not a parameter arbitrarily re-inferred per Mapper call. If the backend changes, you should not assume an existing factory will automatically reload all SQL variants.

## 3. VendorDatabaseIdProvider and Short Names

MyBatis provides `VendorDatabaseIdProvider`. In MyBatis XML configuration, the alias `DB_VENDOR` refers to this provider.

Example configuration fragment:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgres"/>
    <property name="MySQL" value="mysql"/>
    <property name="Oracle" value="oracle"/>
    <property name="Microsoft SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

The fragment needs to be placed in a valid position in the MyBatis configuration file, alongside the application's environments and mappers sections. The `name` keys are matched against the corresponding JDBC product name; the `value` attributes are the short IDs the project wants to use in statements.

| Recognized Product Name | Example Database ID |
|---|---|
| PostgreSQL | `postgres` |
| MySQL | `mysql` |
| Oracle | `oracle` |
| Microsoft SQL Server | `sqlserver` |

These short IDs are application conventions, not mandatory MyBatis keywords. If you choose `postgresql` instead of `postgres`, every `databaseId` and related condition must use the same value.

### 3.1. With or Without a Mapping Table

If no name-mapping table is declared, the provider can use the product name returned by metadata directly. When mapping properties are provided, the provider translates the recognized name to the configured ID; an unmatched case can result in a `null` database ID.

The vendor provider performs product-name matching according to its own mechanism, not as a full dialect analyzer. Avoid creating overlapping keys such as an overly broad name alongside a more specific name and relying on property order to determine the meaning.

Do not assume every driver in a database family returns the exact same product name string. Verify the metadata and actual factory value in supported environments.

## 4. Registering the Provider in Spring Boot

With the corresponding integration mechanism of the MyBatis Spring Boot starter, you can provide the provider as a bean:

```java
package example.config;

import java.util.Properties;

import org.apache.ibatis.mapping.DatabaseIdProvider;
import org.apache.ibatis.mapping.VendorDatabaseIdProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DatabaseVendorConfig {

    @Bean
    public DatabaseIdProvider databaseIdProvider() {
        VendorDatabaseIdProvider provider = new VendorDatabaseIdProvider();

        Properties vendors = new Properties();
        vendors.setProperty("PostgreSQL", "postgres");
        vendors.setProperty("MySQL", "mysql");
        vendors.setProperty("Oracle", "oracle");
        vendors.setProperty("Microsoft SQL Server", "sqlserver");

        provider.setProperties(vendors);
        return provider;
    }
}
```

The starter can inject this bean into the auto-configured factory. If the application creates `SqlSessionFactoryBean` manually, you need to wire the provider in the factory creation code itself:

```java
factoryBean.setDataSource(dataSource);
factoryBean.setDatabaseIdProvider(databaseIdProvider);
```

Having a provider bean in the Spring context does not automatically prove every manual factory uses it. In an application with multiple data sources, check each factory individually.

Do not declare the same policy redundantly in multiple places without knowing which configuration source is active. XML configuration, provider beans, and manual factories should form a clear wiring path.

## 5. Selecting Statements with the databaseId Attribute

The Mapper can keep a single API:

```java
package example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductRow> findPage(@Param("offset") long offset,
                              @Param("limit") int limit);
}
```

The XML has variants with the same ID:

```xml
<mapper namespace="example.catalog.ProductMapper">

    <select id="findPage"
            databaseId="mysql"
            resultType="example.catalog.ProductRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="findPage"
            databaseId="postgres"
            resultType="example.catalog.ProductRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="findPage" resultType="example.catalog.ProductRow">
        SELECT id, name
        FROM product
        ORDER BY id
        OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
    </select>

</mapper>
```

`ProductRow` is a model with corresponding `id` and `name`. Real XML must be declared completely according to the MyBatis format the project uses.

The example uses specific variants for MySQL/PostgreSQL and a default variant using OFFSET/FETCH syntax. The default variant is only suitable for database engines and versions where that syntax is actually supported, such as the corresponding SQL Server/Oracle environments.

Not having a `databaseId` does not mean "this SQL runs on every database." It only means this is the default statement according to MyBatis selection rules.

## 6. Precedence Rules Between Specific and Default Statements

For the same namespace and statement ID:

1. A variant whose `databaseId` matches the current database ID takes precedence.
2. A variant without `databaseId` can serve as the default when no specific matching variant exists.
3. A variant tagged with a different database ID is not treated as the current statement just because it has the same method name.

Applied to the example:

| Factory Database ID | Statement Used |
|---|---|
| `mysql` | The `databaseId="mysql"` variant |
| `postgres` | The `databaseId="postgres"` variant |
| `sqlserver` | The default statement, if there is no separate `sqlserver` variant |
| `oracle` | The default statement, if there is no separate `oracle` variant |
| `null` or an ID without a variant | Can use the default; SQL validity remains the application's responsibility |

If only specialized statements are declared and there is no matching or default variant, the mapped statement to call may not be loaded. When calling the Mapper, the application may encounter a statement-not-found error.

Two declarations with the same ID are not always a duplicate error: variants by database ID are a supported mechanism. However, two duplicate declarations for the same selection case can still cause a configuration error, especially when multiple XML files are loaded repeatedly.

## 7. _databaseId in Dynamic SQL

When a database ID is present in the configuration, dynamic SQL can use the `_databaseId` variable to select a syntax fragment:

```xml
<select id="findPage" resultType="example.catalog.ProductRow">
    SELECT id, name
    FROM product
    ORDER BY id
    <choose>
        <when test="_databaseId == 'mysql' or _databaseId == 'postgres'">
            LIMIT #{limit} OFFSET #{offset}
        </when>
        <otherwise>
            OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
        </otherwise>
    </choose>
</select>
```

This is an alternative way of writing the multi-statement same-ID example, not a requirement to add both designs to the same namespace.

Dynamic SQL fits when the difference is small and the shared part remains readable. If each vendor requires a significantly different query structure, separate statements are usually easier to review and test than an oversized `<choose>` block.

`_databaseId` is configuration context, not a parameter callers pass arbitrarily to switch the data source of an executing statement.

## 8. The Provider Is Not a Dialect Converter

After knowing `databaseId=mysql`, MyBatis does not automatically do things like:

- Convert `LIMIT` to `OFFSET/FETCH` or vice versa.
- Replace sequence, identity, or generated-key syntax for the right vendor.
- Rewrite upserts, time functions, JSON types, or row-locking syntax.
- Make all data types and null/boolean rules identical across database engines.

These differences must be expressed in SQL, mappings, TypeHandlers, or appropriate configuration. The provider only creates a selection key so the configuration can branch intentionally.

Variants must preserve the same business contract when that is the goal. For example, `findPage` needs the same ordering, the same offset/limit semantics, and the same result fields across all supported engines.

If one vendor returns extra data or interprets time differently, simply sharing a method name does not make the results equivalent.

## 9. Product Name Does Not Describe Every Version Capability

Two servers with the same product name can differ in version or enabled capabilities. An `oracle` ID does not by itself tell you whether the server supports every Oracle syntax the project wants to use.

If you genuinely need to select by version or another trait, you can write a custom `DatabaseIdProvider` conforming to the API contract to read the needed metadata and return a clearly designed ID.

Do not split into too many IDs just to hide the fact that supported database versions have not been defined. First define the application's support scope, and then split variants only when there is a necessary difference.

When the expected database engine is not recognized, consider failing fast instead of silently using a default that may have invalid syntax. A fail-fast policy should be designed alongside configuration and startup checks.

## 10. Relationship to Multiple DataSources and Routing

With two fixed factories:

```text
factory A --> PostgreSQL --> databaseId=postgres
factory B --> MySQL      --> databaseId=mysql
```

Each factory maintains its own configuration and matching statements. Mappers must be bound to the right factory/template; the provider does not replace `@MapperScan` or source-selection qualifiers.

With a routing data source that can point to multiple vendors behind it, do not assume a provider invoked at factory creation will re-select the dialect per request. The connection used for detection at startup may only reflect one route at that moment.

If routes genuinely have different dialects, an appropriate and verified factory/statement architecture is needed. Changing a routing variable after mapped statements have been loaded does not automatically recompile the SQL inside for the new vendor.

The provider also does not define cross-source transactions. Having a factory know which vendor it uses does not create a shared commit mechanism across multiple databases.

## 11. Observing the Selected Configuration

You can inspect the database ID after the factory is built:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

System.out.println(configuration.getDatabaseId());

MappedStatement statement = configuration.getMappedStatement(
        "example.catalog.ProductMapper.findPage");

System.out.println(statement.getDatabaseId());
```

`MappedStatement` belongs to `org.apache.ibatis.mapping`. A statement ID value of `null` can mean the default variant was selected; it does not automatically mean the statement is missing.

If the factory's ID is not as expected, check whether the provider is wired, which data source the factory actually uses, and what product name metadata the driver returns.

If the ID is right but the SQL is wrong, check the `databaseId` value in XML, namespace/ID, default fallback, and loaded resources. These two issues sit at different steps of the configuration pipeline.

## 12. Verifying Against Every Supported Database

A test suite should verify both selection and behavior:

| Check | Purpose |
|---|---|
| Factory database ID | Provider accurately detects the actual data source |
| Loaded statement variant | Precedence and fallback rules match design |
| Real Mapper call | SQL is valid for the target driver, schema, and version |
| Business result comparison | Variants return the same meaning, ordering, and expected data types |
| Unsupported vendor | Clear detection or fallback behavior exists |
| Multiple factories | Each factory maintains its own appropriate ID and registry |

Do not just run against one test database and consider all XML branches verified. Statements for other vendors might never be selected in that test's factory.

A test that only inspects the SQL string also cannot verify JDBC types, parameter binding, or server-version syntax. For important variants, integration queries on appropriate representative systems are needed.

## 13. Usage Principles

Use `databaseIdProvider` to clearly identify a factory's vendor context, assign stable IDs, and write variants that uphold the same Mapper contract. Choose fallbacks deliberately instead of treating the default statement as universal SQL.

When combining the provider with data sources, Mapper scanning, and per-dialect testing, the application can keep a consistent Java API while accurately expressing the SQL differences required by each database management system.
