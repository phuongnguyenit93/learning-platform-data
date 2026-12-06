# Reusing Mappings via @ResultMap

When multiple Mapper methods return the same object type, their SQL may differ while their mapping rules are often identical. For instance, finding an account by ID, finding by email, and listing active accounts all need to turn columns `account_id`, `account_email`, and `display_name` into the corresponding Java properties.

If you duplicate `@Results` on every method, a change such as renaming a column alias or adding a TypeHandler has to be updated in multiple places. `@ResultMap` lets a method reference a named result map, sharing a single mapping contract instead of repeating definitions.

This lesson focuses on result map names, namespace scope, conditions for safe reuse, and combining annotation-based SQL with mappings defined in XML.

## 1. Distinguishing @Results, @Result, and @ResultMap

| Component | Role |
| --- | --- |
| `@Result` | Describes a single mapping rule, such as column `account_id` to property `id` |
| `@Results` | Groups mapping rules and can name the result map via its `id` attribute |
| `@ResultMap` | References an already-defined result map to use for the current statement |

Conceptual example:

```java
@Results(id = "accountViewMap", value = {
    @Result(column = "account_id", property = "id", id = true),
    @Result(column = "display_name", property = "displayName")
})
```

defines a named map. Another method uses:

```java
@ResultMap("accountViewMap")
```

to reference that map.

The name `accountViewMap` is the ID of the mapping configuration, not a table name, not a Java property name, and not necessarily the Mapper method name.

```mermaid
flowchart LR
    A[SELECT by ID] --> M[accountViewMap]
    B[SELECT by email] --> M
    C[SELECT list] --> M
    M --> D[AccountView or List of AccountView]
```

MyBatis applies the same rule to each row. Whether the container is a single object or a `List` is determined by the method signature and execution mode, without changing the name of the reused map.

## 2. Example Model

Suppose the table has these columns:

```sql
CREATE TABLE app_account (
    id           BIGINT PRIMARY KEY,
    email        VARCHAR(320) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    enabled      BOOLEAN NOT NULL
);
```

`BOOLEAN` syntax suits many database engines, though dialects vary. When implementing, choose column types and driver support compatible with the target DBMS.

The read object is a JavaBean:

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String email;
    private String displayName;
    private Boolean enabled;

    public AccountView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

Using wrappers `Long` and `Boolean` represents an unset state when mapped data is missing. That does not replace testing; an object with unexpectedly `null` properties can still be returned if configuration or SQL drifts out of sync.

## 3. Defining a Named Map and Reusing It

The example uses Java 17 text blocks to keep SQL readable:

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface AccountMapper {

    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        WHERE id = #{id}
        """)
    @Results(id = "accountViewMap", value = {
        @Result(id = true, column = "account_id",
                property = "id", javaType = Long.class),
        @Result(column = "account_email",
                property = "email", javaType = String.class),
        @Result(column = "display_name",
                property = "displayName", javaType = String.class),
        @Result(column = "enabled",
                property = "enabled", javaType = Boolean.class)
    })
    AccountView findById(@Param("id") Long id);

    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        WHERE email = #{email}
        """)
    @ResultMap("accountViewMap")
    List<AccountView> findByEmail(@Param("email") String email);

    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        WHERE enabled = #{enabled}
        ORDER BY id
        """)
    @ResultMap("accountViewMap")
    List<AccountView> findByEnabled(@Param("enabled") boolean enabled);
}
```

`findById` both declares SQL and defines the named map. The other two methods declare only SQL and reference `accountViewMap`.

The example makes `findByEmail` return a list because the DDL does not yet impose a unique constraint on email. If business rules require unique emails, enforce an appropriate database constraint; you can then design the method to return a single object or `Optional<AccountView>`. Returning a single object does not mean MyBatis arbitrarily picks the first row if SQL returns multiple rows; in standard single-result reading, multiple rows lead to `TooManyResultsException`.

Mapper methods must be registered before calling. With plain MyBatis, register the interface via configuration or `Configuration.addMapper`. In MyBatis-Spring Boot, use the mapper-scanning mechanism suited to the project.

### Meaning of id = true

`@Result(id = true, ...)` marks an identifier field in the result map. Identity information is especially important for nested result-mapping structures, where MyBatis needs to recognize objects when multiple JOIN rows may belong to the same parent or child.

It does not create a primary key on the table, does not add a `UNIQUE` constraint, and does not automatically turn every flat list into a deduplicated set. If a flat SELECT returns three identical rows, simply adding `id = true` is not a general deduplication strategy.

## 4. Namespaces Determine the Full Name of a Result Map

Given the interface:

```text
com.example.account.AccountMapper
```

a map defined with `@Results(id = "accountViewMap", ...)` has the full identifier:

```text
com.example.account.AccountMapper.accountViewMap
```

Within the same mapper, the short form usually suffices:

```java
@ResultMap("accountViewMap")
```

When referencing from another mapper, use the fully qualified identifier:

```java
package com.example.report;

import java.util.List;
import com.example.account.AccountView;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Select;

public interface AccountReportMapper {
    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        ORDER BY id
        """)
    @ResultMap("com.example.account.AccountMapper.accountViewMap")
    List<AccountView> findAllAccounts();
}
```

Conditions for this reference to work:

1. The mapper owning the map is registered in the MyBatis configuration.
2. The mapper using the map belongs to the same `Configuration` or `SqlSessionFactory` containing that definition.
3. The full ID is spelled accurately with the right namespace.
4. The SQL in the consuming mapper returns a compatible column set.

If the application has multiple DataSources and multiple `SqlSessionFactory` instances, a map existing in factory A does not automatically appear in factory B. Configure and register appropriately within each scope of use.

Do not rely on method declaration order inside a Java file as a guarantee of metadata load order. Ensure all required mappers and resources are registered; test configuration initialization and execute the statements referencing the map.

### Two mappers can share the same short ID

These two maps are distinct definitions:

```text
com.example.account.AccountMapper.summaryMap
com.example.admin.AdminAccountMapper.summaryMap
```

Fully qualified naming eliminates ambiguity across namespaces. When a map is widely shared, a meaningful name and full reference help readers immediately locate its source definition.

Within the same namespace, do not declare two different maps with the same ID. Rather than expecting one definition to override the other, assign distinct names reflecting each data shape.

## 5. Reusing a Map Means Reusing a Column Contract

A result map does not merely state "the result is AccountView". It also dictates which column supplies data for which property, along with details like Java type, JDBC type, or TypeHandler when present.

For the map in use, the required column labels are:

```text
account_id
account_email
display_name
enabled
```

Two SELECTs can query different tables or views, have different filters, and use different ordering, as long as they supply a column set with compatible semantics.

The following example breaks that contract:

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE enabled = #{enabled}
    """)
@ResultMap("accountViewMap")
List<AccountView> findEnabledBroken(@Param("enabled") boolean enabled);
```

It both lacks aliases `account_id` and `account_email` and omits the other two columns. Depending on settings and mapping type, some properties may receive defaults or `null`; do not expect MyBatis to always catch missing columns with a clear error.

### Avoid SELECT * for shared contracts

`SELECT *` ties the contract to whatever columns currently exist in the table. With JOINs, multiple tables may also contain columns with the same names like `id`, `name`, or `enabled`.

Select columns explicitly and assign consistent aliases:

```sql
SELECT a.id AS account_id,
       a.email AS account_email,
       a.display_name AS display_name,
       a.enabled AS enabled
FROM app_account a
```

If an alias changes from `account_email` to `email_address`, every statement using the old map must be reviewed. Changing the map solely for one SELECT can silently deprive other SELECTs of data.

## 6. Same Java Type Does Not Always Mean Sharing the Same Result Map

Suppose one screen needs only ID and display name, while another needs email and status. There are two clear options:

- Return the full column set in both and share one map if that cost and contract fit.
- Use a dedicated projection with its own map if the different data shapes have independent meaning.

Example of a summary projection:

```java
package com.example.account;

public class AccountSummary {
    private Long id;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

And the corresponding method:

```java
@Select("""
    SELECT id AS account_id, display_name
    FROM app_account
    WHERE enabled = #{enabled}
    ORDER BY id
    """)
@Results(id = "accountSummaryMap", value = {
    @Result(id = true, column = "account_id", property = "id"),
    @Result(column = "display_name", property = "displayName")
})
List<AccountSummary> findSummaries(@Param("enabled") boolean enabled);
```

Do not attach `accountViewMap` to a method returning `AccountSummary` just because both types have an `id` property. A result map's target type is fixed at its definition; the reusing method's signature does not transform that target type into a new DTO.

Likewise, a `COUNT(*)` query returning a number must not use a result map meant for `AccountView`:

```java
@Select("SELECT COUNT(*) FROM app_account WHERE enabled = #{enabled}")
long countByEnabled(@Param("enabled") boolean enabled);
```

## 7. @ResultMap Does Not Merge Maps into a Single Object

The `value` attribute of `@ResultMap` is an array type, so Java allows the syntax:

```java
@ResultMap({"firstMap", "secondMap"})
```

Do not interpret this as "take properties of firstMap plus properties of secondMap to build one object". A list of result maps is used in statement result handling, particularly for multiple result sets; it is not syntax for inheriting or merging mapping rules for a single row.

If you want to define a complete map extending a base map, Mapper XML provides an `extends` mechanism. `@Results` has no equivalent `extends` attribute to declare inheritance in that way.

Nor should you attach both `@Results` and `@ResultMap` to one method expecting MyBatis to use the referenced map and append inline `@Result` lines. Choose a single complete definition to use, or declare an extended map in XML and reference it.

## 8. Using @ResultMap to Reference an XML Mapping

SQL can live in annotations while the result map lives in XML. This is helpful when you want `autoMapping="false"`, map inheritance, or clear management of nested structures inside a mapping resource.

Suppose the XML has the same namespace as the `AccountMapper` interface:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.account.AccountMapper">

    <resultMap id="accountBaseXmlMap"
               type="com.example.account.AccountView"
               autoMapping="false">
        <id column="account_id" property="id"/>
        <result column="account_email" property="email"/>
        <result column="display_name" property="displayName"/>
        <result column="enabled" property="enabled"/>
    </resultMap>

</mapper>
```

Java method referencing it:

```java
@Select("""
    SELECT id AS account_id,
           email AS account_email,
           display_name,
           enabled
    FROM app_account
    WHERE id = #{id}
    """)
@ResultMap("accountBaseXmlMap")
AccountView findByIdUsingXmlMap(@Param("id") Long id);
```

If the XML uses a different namespace, reference it using that namespace's full name plus the map ID.

### Ensuring the XML resource is loaded

The resource can be placed on the classpath matching the mapper path, for example:

```text
com/example/account/AccountMapper.xml
```

When a mapper interface is registered, MyBatis has a mechanism to look up a matching XML file at the same location and name. Projects can also load XML via mapper resource configuration or `mapper-locations` in Spring Boot integration.

What must be verified is that the resource is actually present on the packaged application's classpath and loaded by the active factory. An XML file sitting in the source directory that gets excluded from resources during build will still fail to provide the result map at runtime.

Do not redefine `accountBaseXmlMap` with `@Results` in the same namespace. Nor should you redeclare the same statement ID in both XML and annotations. Splitting annotation SQL from XML result maps is a valid design choice; duplicating an ID is a configuration error.

### Limitations of autoMapping in @Results

`@Results` lacks an `autoMapping` attribute like the `<resultMap>` element in XML. Explicitly unmapped properties may still be affected by global auto-mapping settings and nested-mapping behavior.

If the requirement is to map strictly the declared fields, an XML result map with `autoMapping="false"` expresses that contract more clearly. Do not assume that listing a few `@Result` entries disables all forms of auto-mapping.

## 9. Extending Mappings in XML and Referencing Them from Annotations

Suppose you want a base map containing only ID and display name, while a full map adds email and status:

```xml
<resultMap id="accountIdentityMap"
           type="com.example.account.AccountView"
           autoMapping="false">
    <id column="account_id" property="id"/>
    <result column="display_name" property="displayName"/>
</resultMap>

<resultMap id="accountFullXmlMap"
           type="com.example.account.AccountView"
           extends="accountIdentityMap"
           autoMapping="false">
    <result column="account_email" property="email"/>
    <result column="enabled" property="enabled"/>
</resultMap>
```

A method needing the full data uses:

```java
@ResultMap("accountFullXmlMap")
```

This is mapping configuration inheritance, not a mechanism for automatically selecting SQL or fetching extra columns. A statement referencing `accountFullXmlMap` must still return the required columns.

Do not use the base map with the full type and expose objects missing many fields if the application treats those fields as required. A dedicated projection remains a better choice when the minimal attribute set has independent meaning in the API.

## 10. Reusing TypeHandlers and Nested Mappings

A result map can hold more behavior than just column renaming:

- Specifying Java types or JDBC types.
- Using a custom TypeHandler to convert enum, JSON, or specialized types.
- Using associations or collections to load child objects.
- Using nested selects and appropriate fetch settings.
- With XML definitions, describing constructors or complex nested structures.

When referencing a map, a method inherits all configurations contained in that map. That brings consistency benefits as well as dependencies you must understand clearly.

### Shared TypeHandlers must preserve the same data semantics

Suppose `status` is converted through a TypeHandler built for codes `A` and `L`. Another query returning strings `ACTIVE` or `LOCKED` under the same `status` alias does not automatically become compatible. Matching aliases are not enough; the value domain and decoding logic must also match the handler.

Changing a TypeHandler in a shared map can alter the behavior of every method referencing that map. Tests must cover different SQL sources, especially when they read from different tables, views, or computed expressions.

### Nested selects can carry N+1 costs

If a map contains an association loaded via a nested select, a list-fetching method using that map can trigger extra queries per parent row. A map convenient for `findById` may not suit `findAll`.

Before reusing a map with nested relationships, determine:

1. How many statements execute when reading one parent vs. many parents?
2. Is the association loaded eagerly or lazily?
3. Within what session and transaction scope is child data available?
4. With JOINs, do identity keys and aliases cleanly distinguish parent from child?

You can separate flat maps from detail maps rather than forcing every read point to use the same object graph. Names like `accountFlatMap` and `accountDetailMap` help readers spot differences in data shape and cost.

## 11. @ResultMap Neither Reuses SQL Nor Enables Caching

Two common misconceptions:

### SQL must still be managed separately

`@ResultMap` reuses the rules for converting a ResultSet into objects. It does not reuse column lists, JOINs, or `WHERE` clauses.

For example, three methods sharing `accountViewMap` still contain three separate SQL queries. When changing an alias, update the corresponding SELECTs. When column lists or SQL fragments need substantial sharing, consider XML SQL fragments or an appropriate SQL provider.

Do not confuse a result map with a stored prepared query. It is result-mapping metadata, not a cached result set from a query execution.

### Caching still depends on configuration and statements

Two methods sharing the same result map do not thereby share cached results. MyBatis also considers the statement, SQL, parameters, and corresponding cache scope.

`@ResultMap` does not enable second-level cache, does not guarantee two calls return the same object reference, and does not make objects immutable. If caching is used, evaluate data lifecycle and whether callers might mutate returned objects separately.

## 12. Diagnosing Map Reference Errors

| Symptom | Cause to Check | Diagnostic Step |
| --- | --- | --- |
| Result map not found | Wrong ID, namespace, or resource not loaded | Verify full identifier and factory configuration |
| Map works in one mapper but not another | Out-of-scope short name or two separate factories | Use full name and confirm shared `Configuration` |
| Some properties are null | Missing alias, column not selected, or wrong property name | Cross-check SQL against every mapping line |
| Error assigning property | Incompatible Java type or property write method | Check getters, setters, constructors, and TypeHandlers |
| Duplicate definition error | Same ID in annotation and XML, or mapper registered twice improperly | Identify where each result map is owned |
| Result type mismatches signature | Using a map from a different DTO | Create a map matching the target type rather than changing only the generic return type |
| Query count spikes sharply | Shared map contains nested select | Measure executed statements and consider flat map or batch loading |

In a test or diagnostic step, you can check whether a map is registered:

```java
String mapId = "com.example.account.AccountMapper.accountViewMap";
boolean registered = sqlSessionFactory.getConfiguration()
        .hasResultMap(mapId);
```

This check proves only that the metadata exists. It does not confirm column aliases are right, values convert to the right types, or all referencing SQL queries are compatible. The next step is still executing each statement with intentional test data.

Result map errors can surface during initialization or when MyBatis resolves incomplete references prior to execution. An application starting up successfully is not enough to prove every mapper works; tests must invoke the critical statements.

## 13. Testing the Reuse Contract

Create test data with distinct property values so mis-mappings are easy to spot. For example, ID `42`, email `map-test@example.com`, display name `Người kiểm thử`, and `enabled` set to `false`.

For each method using the map, verify everything thoroughly:

```java
AccountView account = mapper.findById(42L);

assertEquals(42L, account.getId());
assertEquals("map-test@example.com", account.getEmail());
assertEquals("Người kiểm thử", account.getDisplayName());
assertEquals(Boolean.FALSE, account.getEnabled());
```

Checking only `assertNotNull(account)` can miss cases where the object is instantiated while important properties remain unset.

Useful test groups:

| Group | Expectation |
| --- | --- |
| Same map, SELECT by ID | Each property receives the right column and value |
| Same map, SELECT list | Every row maps accurately, no data lost across rows |
| Query returning zero rows | Single-result or empty-list contract matches design |
| Cross-mapper map reference | Full namespace resolves properly |
| XML inside packaged app | Resource loads when running from the build artifact |
| TypeHandler in shared map | All SQL sources return compatible value domains |
| Map with nested select | Query count and fetch scope match expectations |
| Alias change | Tests depending on the map detect incompatibility |

Test against a real MyBatis configuration, not solely mocked mappers. A mock can return a pre-populated `AccountView` even when `@ResultMap` references a nonexistent name.

## 14. Design Rules to Apply

- Assign an explicit `id` to reusable maps; choose names reflecting type and data shape.
- Within the same namespace, short IDs work; across namespaces, use full identifiers.
- Reuse when SQL returns the same column contract and the same data semantics.
- Keep the map's target type aligned with the method's return type.
- Separate projections and maps when screens or workflows require different data shapes.
- Treat TypeHandlers and nested mappings as part of the shared contract.
- When map inheritance or strict auto-mapping control is needed, consider defining the map in XML and referencing it from annotations.
- Test every statement using a map, because a valid map does not automatically make every SELECT compatible with it.

`@ResultMap` consolidates mapping rules into one named, clearly scoped place. Its value comes from keeping that metadata aligned with the SELECTs using it, backed by tests confirming the returned data is truly accurate.