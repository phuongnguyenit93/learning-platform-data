# Role of MyBatis Generator and Scope of Generated Code

MyBatis Generator, often abbreviated as MBG, helps generate part of the data-access layer from database metadata. It can read table, column, key, and data-type metadata and generate models and mapper code according to the chosen configuration.

MBG's main value is reducing repetitive boilerplate in the persistence layer. It does not replace developers in defining business rules, API contracts, access permissions, or query-specific optimizations. To use it effectively, you need to know clearly what can be regenerated and what must remain application-owned.

## 1. Where does MBG fit in the development workflow?

```text
Managed database schema
            |
            | JDBC metadata + generator configuration
            v
     MyBatis Generator
            |
            v
 Generated models and mappers
            |
            | Compile, load resources, test
            v
  Application using MyBatis
```

MBG is a code-generation tool used during development or build time. It is not a runtime component required for a running MyBatis application to execute individual SQL statements.

Distinguish three roles:

| Component | Role |
|---|---|
| Migration tool | Manages schema changes by version |
| MyBatis Generator | Generates code from schema and configuration |
| MyBatis runtime | Executes mapped statements, bindings, and result mapping at runtime |

Running the generator is not equivalent to creating a migration. Editing a field in a generated Java class does not make MBG alter the database schema in reverse either.

## 2. Generator inputs

Key input groups include:

- **JDBC connection**: driver, URL, and suitable credentials.
- **Schema scope**: catalog, schema, tables, or table-name patterns.
- **Target runtime**: style of mapper code to produce.
- **Output destinations**: packages and directories for models, Java mappers, and XML if applicable.
- **Mapping rules**: model names, property renames, ignored columns, or type overrides where needed.
- **Additional options**: comments, generator plugins, enabled or disabled methods.

Metadata accuracy directly impacts the output. For example, if the generator cannot see a primary key, it cannot be expected to generate the full set of primary-key-based operations as it would when the schema declares one properly.

Always verify the database, schema, and connection account. Two schemas with identically named tables but differing structures can yield syntactically valid code that is wrong for the target application environment.

## 3. Code that can be generated

The exact scope depends on target runtime and configuration. Common categories are:

| Code category | Generated contents |
|---|---|
| Model | Java properties, getters/setters, or model structures per options |
| Java Mapper | Method signatures for reads, inserts, updates, deletes |
| SQL mapping | XML statements or SQL code per chosen runtime |
| Query criteria | Condition-support classes such as `Example` in applicable configurations |
| SQL DSL support | Table/column metadata and mappers using MyBatis Dynamic SQL in matching runtimes |
| Generated-key handling | Related configuration or code when declared and supported by the database |

Tables with composite keys, BLOBs, or specialized types can produce different outputs. Do not assume every table produces a single model with the exact same method set.

MBG offers model-structure options; for instance, a `flat` configuration groups data into one class rather than splitting primary-key, base, and BLOB classes under other rules. The team should pick an appropriate structure and keep it consistent instead of relying on an unverified default.

## 4. Distinguish target runtimes

Common runtime names include:

| Runtime | Output direction |
|---|---|
| `MyBatis3` | Classic-style models and mappers; can use XML and `Example` classes depending on config |
| `MyBatis3Simple` | Simpler set of operations, without the full classic `Example` model |
| `MyBatis3DynamicSql` | Mappers and support structures for building statements with MyBatis Dynamic SQL |

These are directional descriptions for reading configuration. Supported options, features, and compatibility requirements must be verified against the MBG version selected by the project. Do not assume default runtimes behave identically across every version or generator runner.

Also distinguish:

- **MyBatis XML dynamic SQL**: tags such as `<if>`, `<where>`, `<foreach>`.
- **MyBatis Dynamic SQL**: the Java DSL library and model for building SQL, targeted by a dedicated generator runtime.

Both concepts address building SQL, yet they are not the same API. Choosing the Dynamic SQL runtime introduces its corresponding runtime dependency requirements; adding the generator tool to the build does not guarantee the application already has all libraries needed by the generated code.

## 5. Scoped configuration example

Suppose a project wants classic-style code for a PostgreSQL table `public.app_user` with primary key `id`. The example uses `MyBatis3`, `flat` models, and disables `ByExample` methods.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE generatorConfiguration
    PUBLIC "-//mybatis.org//DTD MyBatis Generator Configuration 1.0//EN"
    "https://mybatis.org/dtd/mybatis-generator-config_1_0.dtd">

<generatorConfiguration>

    <properties resource="generator.properties"/>

    <context id="userPersistence"
             targetRuntime="MyBatis3"
             defaultModelType="flat">

        <jdbcConnection
            driverClass="org.postgresql.Driver"
            connectionURL="${db.url}"
            userId="${db.user}"
            password="${db.password}"/>

        <javaModelGenerator
            targetPackage="com.example.generated.user.model"
            targetProject="target/generated-sources/mbg"/>

        <sqlMapGenerator
            targetPackage="mappers.generated"
            targetProject="target/generated-resources/mbg"/>

        <javaClientGenerator
            type="XMLMAPPER"
            targetPackage="com.example.generated.user.mapper"
            targetProject="target/generated-sources/mbg"/>

        <table
            schema="public"
            tableName="app_user"
            domainObjectName="AppUser"
            enableCountByExample="false"
            enableDeleteByExample="false"
            enableSelectByExample="false"
            enableUpdateByExample="false">

            <generatedKey
                column="id"
                sqlStatement="JDBC"
                identity="true"/>
        </table>

    </context>
</generatorConfiguration>
```

Points to read accurately:

- `generator.properties` must be supplied where the MBG runner's resource loader can locate it. Never put real credentials in shared or committed configurations.
- The JDBC driver must be on the classpath of the generator process.
- `targetRuntime` chooses the generated code family; `type="XMLMAPPER"` chooses the matching client style for this example.
- Tables are listed explicitly rather than scanning an entire schema.
- `ByExample` methods are turned off intentionally, not because the framework forbids them.
- `generatedKey` requests JDBC generated-key handling in this configuration; verify it against the real database and driver.

The `target/...` paths are illustrative build outputs. The build setup must ensure directories exist when needed, add Java paths to source sets, and package XML into runtime resources. Successfully generating files does not guarantee the compiler or MyBatis will find them automatically.

## 6. What output can you expect from the example?

Assuming a table with a single primary key, flat model, and no custom plugins, the output typically takes the form:

```text
target/generated-sources/mbg
    com/example/generated/user/model/AppUser.java
    com/example/generated/user/mapper/AppUserMapper.java

target/generated-resources/mbg
    mappers/generated/AppUserMapper.xml
```

Typical classic mapper methods may include:

```java
AppUser selectByPrimaryKey(Long id);

int insert(AppUser row);
int insertSelective(AppUser row);

int updateByPrimaryKey(AppUser row);
int updateByPrimaryKeySelective(AppUser row);

int deleteByPrimaryKey(Long id);
```

This is an illustrative shape, not a fixed interface for every schema. Key types, method names, included columns, and exact models depend on configuration and table metadata.

`Selective` methods typically rely on non-`null` values to decide which columns participate. They cannot inherently distinguish "client omitted the field" from "client wants to clear the value to null." If the application must represent both intents, design dedicated commands and SQL.

When `ByExample` methods are enabled in a supporting runtime, classes like `AppUserExample` may be generated to build predicates. That is a persistence-layer query type, not a request DTO to expose directly on an external API.

## 7. What MBG cannot infer from a schema alone

A table may contain columns:

```text
id
email
password_hash
status_code
tenant_id
version
created_at
```

Reading column names and types alone cannot tell you:

- Who is permitted to view emails or change statuses.
- Where passwords are handled and which fields must never be exposed externally.
- Whether every query must filter by `tenant_id`.
- Whether `version` serves optimistic locking and when it must increment.
- Which status codes can transition to which others.
- Which time zone or convention governs timestamps.
- What field names, response shapes, or errors the API requires.
- How many SQL statements a business flow spans and what transaction boundary it needs.

MBG can be extended via plugins or specialized configuration, but in that case the development team itself is supplying extra rules. Do not mistake team-configured rules for automatic schema inference.

## 8. Responsibilities that should not be handed to a generator by default

| Area | Why the application must decide |
|---|---|
| Services and use cases | Must understand orchestration, business rules, and transactions |
| Controllers or message consumers | Own communication contracts, validation, and error handling |
| Request/response DTOs | Must not blindly mirror all database columns |
| Authorization | Schemas do not fully describe who can do what |
| Tenant filtering | Must be enforced across every relevant access path |
| Optimistic locking | Must check version and react to conflicts |
| Reporting SQL or custom joins | Require use-case semantics and performance tuning |
| Database migrations | Separate controlled schema-evolution process |
| Cache policy | Depends on data, transactions, and consistency needs |
| Indexing and query tuning | Requires workload, execution plans, and measurement |

A generator reduces CRUD boilerplate, not the need for application architecture. If an extended tool generates services or APIs from team templates, review those contracts as application-owned code.

## 9. Be careful with primary-key CRUD

An auto-generated operation can mean:

```sql
DELETE FROM app_user
WHERE id = ?
```

In a multi-tenant system, the real requirement may be:

```sql
DELETE FROM app_user
WHERE id = ?
  AND tenant_id = ?
```

The signature `deleteByPrimaryKey(id)` does not add a tenant filter just because the table has a `tenant_id` column. Similarly, an update does not automatically include:

```sql
AND version = ?
```

nor does it report conflicts per contract unless you design optimistic locking explicitly.

Broad CRUD methods should be used only where appropriate. Disable unwanted generated methods, shield mappers from external layers, or write dedicated mappers for sensitive commands.

In particular, broad conditional operations need rules for empty conditions. Never pass an empty criteria object into a delete/update method assuming the generator automatically rejects full-table operations.

## 10. Generated code and handwritten code must have clear boundaries

One layout can be:

```text
com.example.generated.user
    model
        AppUser
    mapper
        AppUserMapper

com.example.user
    persistence
        UserProfileMapper
        UserProfileRow
    application
        UserProfileService
    api
        UserProfileResponse
```

Where:

- `AppUser` and `AppUserMapper` are owned by the generator.
- `UserProfileMapper` holds handwritten custom SQL.
- The service decides which mapper to use for each flow.
- External DTOs are designed independently rather than reusing generated table models.

Projects do not have to use these exact packages. What matters is that every file has a clear owner: regenerated from config or maintained as application code.

Avoid adding business methods directly into a Java interface that will be regenerated. A separate adapter or mapper keeps custom scope much clearer than relying on implicit tool merge capabilities.

## 11. Example of a query best handwritten

An endpoint only needs tenant-scoped profile fields, without password hashes or internal notes:

```java
public interface UserProfileMapper {
    UserProfileRow findProfile(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

```xml
<select id="findProfile" resultMap="userProfileMap">
    SELECT id,
           display_name,
           email,
           status_code,
           version
    FROM app_user
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>
```

This example assumes `userProfileMap` is explicitly defined for the `UserProfileRow` projection in the appropriate mapper namespace. `@Param` is MyBatis's annotation.

Even when `AppUserMapper.selectByPrimaryKey` exists, a dedicated mapper adds value because:

- Data is selected precisely as needed without reading unnecessary sensitive columns.
- Tenant filtering lives directly in the SQL predicate.
- The result type does not have to match the entire table structure.
- The query can be tuned for the endpoint without editing generator-owned code.

Not every query needs to be handwritten. The goal is using generated code where it fits and retaining full control to write SQL whenever requirements diverge from basic CRUD.

## 12. Regenerating code does not guarantee preserving every manual edit

Overwrite or merge behavior depends on the runner, configuration, and file type. Never assume every handwritten Java or XML change will automatically survive.

For classic XML, MBG uses markers—typically inside comments—to recognize sections it generated. Editing generator-owned sections directly may cause the next regeneration to replace them. Removing comments or changing merge behavior can also yield unexpected results.

Practical guidelines:

1. Never hand-edit files designated for regeneration.
2. Never strip generator markers and expect merges to keep working as before.
3. Never enable an option suppressing all comments without understanding its effect on your workflow.
4. Test regeneration into a controlled output and inspect diffs.
5. Keep custom code in separate team-owned files.

Overwrite settings only govern whether the tool may replace files under its rules; they do not protect manual edits. Conversely, disabling overwrite does not ensure the build uses the latest version rather than a stale file or differently named output.

## 13. Two strategies for managing generated output

### 13.1. Generate during build and do not commit outputs

```text
Provision versioned test schema
            |
            v
     Run generator
            |
            v
Compile models/mappers + package XML
            |
            v
       Run tests
```

The advantage is reproducible output straight from configuration. In return, the build environment needs a deterministic input schema, drivers, tools, and proper source/resource wiring. Builds must never depend on an arbitrarily mutating database.

When output sits in `target` or `build`, a clean step deletes it. The pipeline must run generation before compiling and packaging resources.

### 13.2. Commit generated code alongside schema changes

The team runs the generator in a controlled environment, reviews the diff, and commits the generated files with the related configuration or migration.

The advantage is that reviewers see changes directly and application builds do not need a database connection just to generate code. The trade-off is needing discipline to prevent stale outputs out of sync with the schema or manual edits inside generated files.

Both strategies can be valid. Pick one consistently, pin tool versions, and maintain reproducibility. Never let individual machines run different tool versions while writing into a shared source directory.

## 14. Input security and limiting generation scope

You do not need database administrator credentials just to let a generator read metadata. Grant privileges appropriate to the database and tool, and verify the generator sees the intended schema.

Helpful practices:

- Use a development schema or one built from migrations instead of pointing directly at a production database.
- Never commit passwords in XML, property files, or shared scripts.
- Never print credentials into build logs.
- Specify tables or schema scope explicitly.
- Review the list of expected files before accepting a large generation run.

Wildcard table names can be convenient, yet they also cause generated files to multiply whenever new tables appear in a schema. For modules with clear boundaries, explicit table lists make changes easier to review.

## 15. What to check when the schema changes

| Schema change | Potential impact |
|---|---|
| Add column | Generated models and statements may change |
| Rename column | Properties, SQL, caller code, and custom mappings may break |
| Change column type | Java types, `JdbcType`, handlers, and arithmetic may change |
| Add or change primary key | Key-based method signatures may change |
| Add BLOB | Model hierarchy or statement sets may change per config |
| Change nullability or default | Revisit inserts/updates and application validation |
| Add version column | Does not automatically create an optimistic-locking policy |

Adding a property to a generated model does not mean the API should expose a new field. This is an important reason to keep external DTOs separate from table-generated models.

Default value changes also need verification with real SQL. An insert listing a column with value `null` behaves differently from an insert omitting the column so the database applies its default. The name `insertSelective` is no substitute for understanding schema and input semantics.

## 16. Testing after generation

There is no need to test every generator-created getter and setter. Focus on integration contracts and critical assumptions:

1. Generated Java compiles with the chosen runtime dependencies.
2. XML resides on the classpath with matching namespaces.
3. Mappers are registered in the right `SqlSessionFactory`.
4. Column types read and write properly, especially timestamps, enums, JSON, BLOBs, or specialized types.
5. Generated keys populate the right property.
6. Selective methods behave properly with `null` values and database defaults.
7. Handwritten SQL remains compatible after schema changes.
8. Tenant, version, and authorization rules are not bypassed via another mapper path.

If using the Dynamic SQL runtime, tests must exercise the packaged mapper and DSL library together. If using XML, verify resource packaging rather than merely Java compilation.

Re-running generation without schema or config changes should produce stable output under your team's workflow. If diffs churn due to environment, timestamps, or fluctuating metadata, identify the cause before relying on it in CI.

## 17. When to use MBG and when benefits may be small

MBG is typically beneficial when:

- Many tables share repetitive basic persistence operations.
- Schemas are well managed with clean metadata.
- The team agrees on a clear regeneration, review, and test workflow.
- Generated models remain confined to the persistence layer.

Benefits may be smaller when:

- Only a few specialized queries need careful optimization.
- Most reads are joins or reports with custom projections.
- Generic CRUD fails required tenant, status, or version constraints.
- The team frequently edits generated code manually without ownership boundaries.

You do not have to choose one approach exclusively across the entire application. You can use the generator for suitable CRUD areas while writing dedicated mappers for specialized queries and commands.

## 18. Common misconceptions

**"With MyBatis Generator, we won't need to write SQL."**

The generator reduces repetitive SQL. Specialized SQL, tuned queries, complex counts, and business-conditional commands still require design.

**"A table-generated model is a complete domain model."**

It primarily reflects stored data. Invariants and business behaviors do not emerge fully from table metadata alone.

**"Adding a version column makes generated updates overwrite-safe."**

Never assume that. You need version predicates, version increments, and row-count handling configured or written explicitly.

**"Generation succeeded, so the application integration is done."**

You still need compilation, resource packaging, mapper registration, and database tests.

**"Add a method to a generated mapper and the tool will keep it next time."**

There is no universal guarantee. Keep custom code in team-owned areas and understand the exact overwrite/merge mode in use.

**"The generator replaces migrations."**

No. Migrations manage schemas; the generator consumes schemas as input to produce code.

MBG works best when inputs are controlled, outputs are reproducible, and responsibilities are cleanly divided. Use it to build repetitive infrastructure while leaving SQL semantics, transactions, access control, and data contracts under explicit application control.