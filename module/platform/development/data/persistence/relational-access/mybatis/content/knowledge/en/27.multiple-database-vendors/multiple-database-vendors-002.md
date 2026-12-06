# Declaring Statements by databaseId

MyBatis allows declaring multiple SQL variants with the same mapper ID and tagging each variant with a `databaseId`. When building the configuration, MyBatis selects the statement matching the current database ID. The service still calls the same Java method, while the SQL can vary by database management system.

This mechanism is useful for pagination, upserts, vendor-specific functions, or key generation approaches. It does not automatically translate all SQL into multiple dialects and does not replace data-source selection mechanisms. To use it properly, you need consistent database IDs, fallback rules, and result contracts across variants.

## 1. Three Identifiers to Distinguish

| Identifier | Example | Role |
|---|---|---|
| Mapper namespace | `example.product.ProductMapper` | Groups mapped statements, usually matching the Java interface |
| Statement ID | `findPage` | Binds to the mapper method |
| Database ID | `postgresql`, `mysql` | Selects the appropriate variant in the current configuration |

The full ID of a statement remains:

```text
example.product.ProductMapper.findPage
```

The application does not append suffixes like `.postgresql` or `.mysql` when calling it. The `databaseId` attribute is metadata for MyBatis to pick the definition, not something added to the method name.

```text
ProductMapper.findPage(...)
          |
          v
Factory with databaseId = postgresql
          |
          v
findPage variant for postgresql
```

## 2. Where Does the Database ID Come From?

The common approach is configuring a `DatabaseIdProvider`. `VendorDatabaseIdProvider` reads database engine information from JDBC metadata and maps it to a short name defined by the project.

Example short names:

```text
PostgreSQL            -> postgresql
MySQL                 -> mysql
Microsoft SQL Server  -> sqlserver
```

The name on the left relates to the product name provided by the JDBC driver, not the driver class name, JDBC URL, or data-source bean name. The name on the right is the string that will appear in the `databaseId` attribute of the mapper XML.

If the project uses `pg` in the provider but the XML uses `postgresql`, those two values are not automatically treated as equivalent. Keep a consistent convention with exact casing.

## 3. Configuring the Provider in MyBatis XML

The declaration can be placed inside `<configuration>` following MyBatis configuration element order, after environments if present and before mappers:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgresql"/>
    <property name="MySQL" value="mysql"/>
    <property name="Microsoft SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

`DB_VENDOR` is the built-in alias for the product-name-based provider. The provider needs the corresponding environment's data source to read metadata.

If no property mapping is provided, the vendor provider can use the JDBC product name as the database ID. If mappings are present, ensure the actual product name is mapped according to the provider's rules; an unmapped product can yield a null database ID.

Therefore, checking the final database ID value is better than assuming it is right just because the URL starts with `jdbc:postgresql:`.

Metadata reading may also need database access while building the factory. If the data source cannot connect, a provider/factory initialization failure should be diagnosed as part of the configuration path, not as a statement-name error.

## 4. Configuring the Provider as a Bean in Spring Boot

With the MyBatis Spring Boot starter auto-configuring the factory, you can declare:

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

        Properties vendorNames = new Properties();
        vendorNames.setProperty("PostgreSQL", "postgresql");
        vendorNames.setProperty("MySQL", "mysql");
        vendorNames.setProperty("Microsoft SQL Server", "sqlserver");

        provider.setProperties(vendorNames);
        return provider;
    }
}
```

The configuration class must be loaded by Spring. For application-created factories, pass the provider to the factory bean itself:

```java
factoryBean.setDatabaseIdProvider(databaseIdProvider);
```

A bean existing in the context does not automatically guarantee every manual factory uses it.

Choose provider ownership clearly. If the XML already declares a provider, do not add a competing Spring provider without checking how the two configuration sources interact in the project's factory creation path.

## 5. Statement Selection Rules

MyBatis has two kinds of definitions:

- Definition without `databaseId`: generic version, usable as a fallback.
- Definition with `databaseId`: version dedicated to the corresponding database ID.

For the same namespace and ID:

| Configuration Database ID | Available Definitions | Selected Statement |
|---|---|---|
| `postgresql` | Generic and `postgresql` | `postgresql` version |
| `mysql` | Generic and `postgresql` | Generic version |
| `mysql` | Only `postgresql` | No matching statement |
| null | Generic and vendor versions | Generic version |
| null | Only vendor versions | No matching statement |

If both a generic version and a version matching the database ID exist, the matching one takes precedence. There is no need to rely on "whichever definition appears last in the XML" to override.

Two definitions with the same ID and the same database ID in a single configuration are not a valid override mechanism. They can cause duplicate mapped statement errors; remove duplicate declarations or double-loaded resources.

## 6. Pagination Example: Keeping the Java Interface Intact

The example below uses a generic statement with `OFFSET/FETCH`, a PostgreSQL variant using `LIMIT/OFFSET`, and a MySQL variant using `LIMIT offset, count` syntax.

The generic version is only considered valid on database engines/versions that actually support that syntax. "Not tagged with databaseId" does not mean MyBatis certifies the SQL runs on every database.

### 6.1. Model and Mapper

```java
package example.product;

public class ProductRow {
    private long id;
    private String name;

    public long getId() {
        return id;
    }

    public void setId(long id) {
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

```java
package example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductRow> findPage(@Param("offset") long offset,
                              @Param("limit") int limit);
}
```

Callers need to validate non-negative offset, positive limit, and an appropriate maximum bound. Ordering by a unique `id` keeps pagination results deterministic over a static dataset.

### 6.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductMapper">
    <resultMap id="productRow" type="example.product.ProductRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <select id="findPage" resultMap="productRow">
        SELECT id, name
        FROM product
        ORDER BY id
        OFFSET #{offset} ROWS
        FETCH NEXT #{limit} ROWS ONLY
    </select>

    <select id="findPage"
            databaseId="postgresql"
            resultMap="productRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="findPage"
            databaseId="mysql"
            resultMap="productRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{offset}, #{limit}
    </select>
</mapper>
```

All three definitions have the same ID and the same result map. A single factory selects only the matching definition according to the rules above.

With the illustrated provider:

| Configuration Value | Definition Used in Example |
|---|---|
| `postgresql` | Has `databaseId="postgresql"` |
| `mysql` | Has `databaseId="mysql"` |
| `sqlserver` | Generic version without databaseId, with SQL Server versions supporting OFFSET/FETCH |
| null or other value | Generic version is selected in mapping terms; whether the syntax executes still must be verified |

## 7. When You Do Not Want a Generic Fallback

If there is no verified generic SQL for the remaining vendors, you can declare only the supported variants:

```xml
<select id="findPage" databaseId="postgresql" resultMap="productRow">
    SELECT id, name
    FROM product
    ORDER BY id
    LIMIT #{limit} OFFSET #{offset}
</select>

<select id="findPage" databaseId="mysql" resultMap="productRow">
    SELECT id, name
    FROM product
    ORDER BY id
    LIMIT #{offset}, #{limit}
</select>
```

When the database ID has no matching version, the statement may not be registered and calling the mapper will fail unless checked beforehand. You can proactively verify required statements at startup to report unsupported configurations earlier.

Omitting a fallback can be an intentional choice to avoid running an unverified dialect. Conversely, when a valid generic version exists, using a fallback helps reduce duplicate SQL.

## 8. Fallback Is a Loading Rule, Not Runtime Error Handling

MyBatis does not follow a workflow like:

```text
Run PostgreSQL SQL
   -> if it fails, try MySQL
   -> if it still fails, run generic version
```

The statement is chosen when building the configuration / loading mappings. If the selected SQL has a syntax error or database version incompatibility, the call fails; it does not automatically switch to another definition.

Therefore, fallback should not be used as a trial-and-error mechanism to discover the database at runtime.

## 9. Database ID Does Not Select Data Sources Per Request

The database ID is determined for the configuration/factory during construction. It does not re-read the product name on every mapper call.

If an application uses PostgreSQL and MySQL concurrently, the standard approach is creating a factory per data source, where each factory receives that source's database ID, and then wiring mappers to the right group.

```text
Factory A -> PostgreSQL -> databaseId postgresql -> PostgreSQL variant
Factory B -> MySQL      -> databaseId mysql      -> MySQL variant
```

A routing data source switching between different database engines under the same factory does not automatically make MyBatis re-select mapped statements per request. If the factory already loaded one vendor's variants, switching the underlying connection can send the wrong SQL to another vendor.

Design an appropriate routing/factory mechanism instead of mutating `Configuration.databaseId` on a live shared factory. Changing that property does not safely reload all previously selected statements.

## 10. Comparison with the _databaseId Variable in Dynamic SQL

MyBatis also provides `_databaseId` for dynamic SQL in the appropriate context. You can use a single statement with small branches:

```xml
<select id="findPageDynamic" resultMap="productRow">
    SELECT id, name
    FROM product
    ORDER BY id
    <choose>
        <when test="_databaseId == 'mysql'">
            LIMIT #{offset}, #{limit}
        </when>
        <otherwise>
            OFFSET #{offset} ROWS
            FETCH NEXT #{limit} ROWS ONLY
        </otherwise>
    </choose>
</select>
```

This is an alternative when the difference is small and the fallback is supported. If used in practice, the interface needs a corresponding `findPageDynamic` method.

| Approach | When Suitable |
|---|---|
| Multiple statements with same ID, different databaseId | SQL differs significantly; want each variant independent and easy to read |
| Single statement with `_databaseId` | Only a short segment changes; large shared portion |

`_databaseId` still reflects the factory's configuration and does not turn a single factory into an automatic per-request dialect switcher across data sources.

Do not take a vendor string arbitrarily sent by a client to splice an SQL branch via `${...}`. Data parameter values still need to be bound with `#{...}`.

## 11. Variant Contracts Must Be Equivalent

Keeping the same method name is not enough if variants have different semantics. Verify that:

- Returned columns and aliases match the result mapping.
- Sort order and handling of duplicate/null values satisfy the contract.
- Offset, limit, and bound rules have the same meaning.
- Numeric, temporal, and string types map accurately.
- For DML, row counts and generated keys are handled properly by the driver/engine.

For instance, upsert forms across database engines can differ in reported affected row counts or key-return behavior. Do not apply a universal `affectedRows == 1` check across all variants without verifying the contract.

Similarly, two functions with similar names where one returns transaction start time and the other returns current wall-clock time are not implicitly equivalent in business logic.

## 12. Database ID Does Not Implicitly Express Feature Versions

Two versions of the same database engine can report the same JDBC product name while supporting different syntax. Mapping `sqlserver` or `postgresql` does not prove every feature of the SQL used exists in the deployed version.

Define the supported version range and test within that range. If feature differences genuinely require separation by capability/version, you can design a custom provider or appropriate configuration structure, while keeping rules simple and observable.

Do not expand database IDs into an arbitrary set of names to the point where every mapper has to guess its own meaning. ID names are a shared contract across the entire configuration.

## 13. Inspecting the Selected Statement

Inspect metadata on the right factory:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

String actualDatabaseId = configuration.getDatabaseId();

String statementId = "example.product.ProductMapper.findPage";
MappedStatement statement = configuration.getMappedStatement(statementId);

System.out.println("Configuration databaseId = " + actualDatabaseId);
System.out.println("Selected statement databaseId = " + statement.getDatabaseId());
```

`MappedStatement` belongs to `org.apache.ibatis.mapping`.

Two values can differ meaningfully:

- Configuration is `postgresql`, selected one has `postgresql`: specific variant was chosen.
- Configuration is `sqlserver`, selected one has null database ID: using the generic version in the example.

A null database ID on a mapped statement does not by itself prove the provider failed. Inspect both the configuration's database ID and the set of declared variants.

You can pre-check required statements:

```java
if (!configuration.hasStatement("example.product.ProductMapper.findPage")) {
    throw new IllegalStateException("No matching findPage statement found");
}
```

If the application has multiple factories, inspect each factory; results from the default factory do not prove other mappers are wired correctly.

## 14. Testing Against Every Supported Database

A test matrix should cover:

| Case | What to Verify |
|---|---|
| PostgreSQL with ID `postgresql` | Selects the right variant and query returns the right page |
| MySQL with ID `mysql` | LIMIT parameter order matches offset/count |
| Vendor using generic version | Fallback SQL is genuinely supported |
| Provider returns null | Behavior for generic version / missing statement is clear |
| Misnamed database ID | Detects that the variant is not selected |
| Duplicate definitions with same ID/vendor | Misconfiguration is caught, not silently overridden |
| DML with variants | Row count, generated keys, and rollback match the contract |
| Packaged artifact | Provider and mapper XML are present in the runtime artifact |

For sample pagination queries, prepare data with a known order and test the first page, middle page, last page, and boundary limits.

Do not run only on an in-memory database and conclude vendor variants work. A test database may accept a subset of another engine's syntax while differing in driver, data types, or semantics.

You can reuse the same mapper contract tests across multiple real/representative database environments to reduce behavioral drift across variants.

## 15. Common Pitfalls

| Symptom | Where to Check |
|---|---|
| Specific version not used | Does the final database ID match the XML attribute exactly? |
| Mapper bean exists but statement is missing | No generic version or vendor-matching version; XML might also not be loaded |
| Generic version used unexpectedly | Provider returned a different ID/null or product mapping is wrong |
| Syntax error despite fallback | Fallback does not run automatically after an error; statement was chosen at configuration time |
| Duplicate statement | Same ID/vendor declared twice or XML loaded multiple times |
| Works on one factory, fails on another | Provider, data source, and mapper linkage are mismatched |
| Wrong SQL when switching routing source | One factory does not re-select mapped statements per connection |
| Works on newer DB version, fails on older one | Database ID only identifies the vendor per configured contract, not version capabilities |

When diagnosing, start from `Configuration.getDatabaseId()`, then inspect the selected mapped statement and actual SQL. Do not look only at a `databaseId` attribute in XML and conclude that variant is definitely being used.

## 16. Organization Principles

Establish a shared database ID convention for the module, select the provider in one clear place, and keep SQL variants aligned on parameter and result contracts. Use the generic version for portions verified to be shared; use specific variants for genuine differences and check for missing support early when needed.

`databaseId` helps keep the Java interface stable while SQL expresses dialects clearly. The value of this mechanism lies in observable and testable selection, not in hiding every difference between database engines from application design.
