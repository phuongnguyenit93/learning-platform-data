# Verifying Effective Runtime Configuration Instead of Just Reading Declared Values

## Lesson Objectives

Seeing a value in XML or a config file does not prove MyBatis is actively using that value. The file may not have been loaded, a property may have been overridden, a Mapper may belong to a different factory, or a statement may declare its own setting overriding the global default.

This lesson belongs to the **Configuration** chapter of the **MYBATIS** module. Its goal is to verify the configuration actually governing explicit SQL authoring, parameter binding, and result mapping, while preparing diagnostics for transactions, caching, batching, `TypeHandler`, testing, and Spring Boot integration.

After this lesson, you will be able to:

- Distinguish declared values, runtime object state, and observed execution behavior.
- Inspect the right `SqlSessionFactory`, `Configuration`, `MappedStatement`, and `BoundSql`.
- Verify the active data source and selected states on an actual connection.
- Explain why global defaults can differ from an individual statement or session's settings.
- Design small, controlled checks with clear expected outcomes to prove behavior.
- Record diagnostic configuration details without exposing secrets in logs.

## 1. Three Levels of Evidence About Configuration

Suppose you see:

```xml
<setting name="mapUnderscoreToCamelCase" value="true"/>
```

There are three distinct questions:

1. **Declaration:** which file contains this line, and is that file packaged in the running artifact?
2. **Runtime:** does the `Configuration` of the factory serving the Mapper report `true`?
3. **Behavior:** does the specific query map column `display_name` to property `displayName` as expected?

| Level of Evidence | Example | What It Does Not Yet Prove |
|---|---|---|
| Declared content | XML line has value `true` | That the file was loaded and not overridden |
| Runtime object | Getter on `Configuration` returns `true` | That the specific query uses that mapping path and has matching data |
| Observed behavior | Object receives `displayName` in a controlled test | That every other query is right or performance is good |

All three levels complement one another. Looking only at output logs without knowing configuration and data can also mislead. For instance, an SQL alias or explicit `resultMap` can produce the right mapping even without relying on underscore-to-camelCase.

## 2. Tracing from Declared Source to Execution

```mermaid
flowchart TD
    A[XML, properties, Java code, integration config] --> B[Merge and initialization process]
    B --> C[Active SqlSessionFactory]
    C --> D[Runtime Configuration]
    D --> E[Method's MappedStatement]
    P[Invocation parameters] --> F[BoundSql]
    E --> F
    C --> S[Session and executor selection]
    S --> G[JDBC statement and connection]
    F --> G
    G --> H[DBMS behavior and Java result]
```

At every step, a choice can alter the outcome:

- Properties from Java code can override values read from files.
- A customizer or Java config block can alter settings before the factory is used.
- A Mapper may be bound to a different factory in a multi-datasource app.
- A statement may specify its own timeout or fetch size.
- Dynamic SQL generates different statements based on parameters.
- A session may select an executor other than the default.
- The driver or DBMS has its own rules for timeouts, fetch size, locks, and data types.

Thus, "effective configuration" must be tied to specific questions: effective on which factory, which statement, which session, and which invocation?

## 3. Start with the Right Factory

### 3.1. One Project Can Have Multiple Configurations

Example:

```text
customerFactory → customerDataSource → CustomerMapper
reportFactory   → reportDataSource   → ReportMapper
```

Changing `customerFactory`'s configuration does not mean `ReportMapper` changes. In a Spring app, injecting a `SqlSessionFactory` does not prove it is the factory a given Mapper actually uses.

Facts to establish first:

- Which factory was built from which file or Java configuration.
- Which Mappers are registered and bound to which factory.
- Which `Environment` and `DataSource` the factory uses.
- Which artifact and deployment configuration are running.

In plain MyBatis, passing the factory into consuming components keeps this relationship clear. In MyBatis–Spring, inspect scanner config, factory/template references, and bean wiring when multiple data sources exist.

### 3.2. Do Not Build a New Factory Just to Inspect

Re-reading XML to build another factory checks whether the file is valid, yet does not inspect the object currently serving requests.

Instead, obtain the exact factory on the execution path you are diagnosing:

```java
Configuration configuration = activeFactory.getConfiguration();
```

Here, `activeFactory` must be the factory actually chosen by the application for that workload. A variable name guarantees nothing; trace from where sessions are opened or where the integration layer constructs Mappers.

## 4. Reading a Snapshot of Runtime Configuration

The example below takes an initialized factory and prints a selective set of metadata:

```java
import javax.sql.DataSource;

import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public class MyBatisConfigurationSnapshot {
    public static void print(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        Environment environment = configuration.getEnvironment();

        System.out.println("mapUnderscoreToCamelCase="
            + configuration.isMapUnderscoreToCamelCase());
        System.out.println("autoMappingBehavior="
            + configuration.getAutoMappingBehavior());
        System.out.println("defaultExecutorType="
            + configuration.getDefaultExecutorType());
        System.out.println("defaultStatementTimeout="
            + configuration.getDefaultStatementTimeout());
        System.out.println("defaultFetchSize="
            + configuration.getDefaultFetchSize());
        System.out.println("localCacheScope="
            + configuration.getLocalCacheScope());
        System.out.println("cacheEnabled="
            + configuration.isCacheEnabled());
        System.out.println("lazyLoadingEnabled="
            + configuration.isLazyLoadingEnabled());
        System.out.println("databaseId=" + configuration.getDatabaseId());

        if (environment == null) {
            System.out.println("environment=<none>");
        } else {
            System.out.println("environmentId=" + environment.getId());
            System.out.println("transactionFactory="
                + environment.getTransactionFactory().getClass().getName());
            DataSource dataSource = environment.getDataSource();
            System.out.println("dataSourceType="
                + dataSource.getClass().getName());
        }
    }
}
```

Take this snapshot after configuration completes and before or during needed diagnostics. This is not a recommendation to print configuration on every request.

### How to Interpret Selected Values

| Value | What Can Be Concluded | What Should Not Be Concluded Immediately |
|---|---|---|
| `defaultStatementTimeout=10` | Global config has a 10-second default timeout | Every operation stops at exactly 10 seconds |
| `defaultExecutorType=SIMPLE` | Factory defaults to `SIMPLE` executor | Every session opens with `SIMPLE` |
| `cacheEnabled=true` | Config permits second-level caching per MyBatis rules | Every Mapper has a second-level cache and every query hits cache |
| `localCacheScope=STATEMENT` | Local cache scope is set to statement level | No caching exists at any layer |
| `lazyLoadingEnabled=true` | Global lazy loading default is enabled | Every property of every object loads lazily |
| `dataSourceType` is a wrapper | Outer data source has that wrapper class | You already know the inner pool or endpoint |

A wrapper can wrap a pool or routing data source. Never cast or unwrap arbitrarily based on class name alone; use the system's data-source management APIs and resource ownership contracts.

## 5. Inspecting Properties Without Confusing Them with Final State

If the configuration uses properties:

```java
Properties variables = factory.getConfiguration().getVariables();
```

you can verify required keys or confirm values were supplied. In MyBatis core, XML child properties have lower precedence than external files, and `Properties` passed to the builder have higher precedence than both for matching keys.

However, `getVariables()` is not a complete snapshot of all runtime settings:

- Settings can be configured directly via Java code without properties.
- `DataSource` can be created externally and attached to configuration.
- The variables set does not track the full history of which source supplied each key.
- Substituted placeholders may already have been baked into other objects.

If provenance is needed, have the application record source labels during merging—such as "db.url came from deployment config"—rather than trying to reverse-engineer it from the final string.

Never log raw `variables`, configuration objects, or unmasked URLs containing sensitive info. This set may hold passwords, tokens, and private connection parameters.

## 6. Inspecting Specific Mappers and MappedStatements

A global setting is not necessarily the final value for a statement. Retrieve the statement by its fully qualified ID:

```java
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.session.Configuration;

Configuration configuration = factory.getConfiguration();
String statementId = "example.mapper.CustomerMapper.search";

if (!configuration.hasStatement(statementId)) {
    throw new IllegalStateException("Missing statement: " + statementId);
}

MappedStatement statement = configuration.getMappedStatement(statementId);

System.out.println("statementId=" + statement.getId());
System.out.println("resource=" + statement.getResource());
System.out.println("sqlCommandType=" + statement.getSqlCommandType());
System.out.println("statementType=" + statement.getStatementType());
System.out.println("timeoutMetadata=" + statement.getTimeout());
System.out.println("fetchSizeMetadata=" + statement.getFetchSize());
System.out.println("useCache=" + statement.isUseCache());
System.out.println("flushCacheRequired=" + statement.isFlushCacheRequired());
System.out.println("hasAssociatedCache=" + (statement.getCache() != null));
System.out.println("databaseId=" + statement.getDatabaseId());
```

This assumes `factory` is the factory for the execution path under inspection and the statement is registered. Short names like `search` are ambiguous when multiple namespaces share method names; prefer fully qualified IDs.

### 6.1. Per-Statement Timeout and Fetch Size

Example:

```xml
<settings>
    <setting name="defaultStatementTimeout" value="10"/>
    <setting name="defaultFetchSize" value="100"/>
</settings>
```

A statement may declare:

```xml
<select id="exportCustomers"
        resultType="example.CustomerRow"
        timeout="30"
        fetchSize="500">
    SELECT id, email
    FROM customers
    ORDER BY id
</select>
```

For this statement, inspect its statement-level timeout/fetch-size metadata instead of assuming the app "uses timeout 10 and fetch size 100."

When per-statement metadata has no override, statement preparation can fall back to `Configuration` defaults. Transaction timeout, driver behavior, cancellation support, and DBMS limits can also affect observed behavior.

Fetch size is a hint for JDBC row retrieval as supported by the driver. It is not the query's maximum row count and does not add SQL pagination.

### 6.2. Source Metadata Helps Trace the Exact Declaration

`getResource()` can identify where a statement was configured. It helps when you suspect the same namespace appears in multiple resources or the app is loading a different XML file than the one you edited.

This value is not always a directly openable filesystem path. For annotations or integration mechanisms, it may be a descriptive source label. Use it as a clue, not sole proof of the entire packaging path.

### 6.3. ResultMap and TypeHandler Also Require Per-Query Inspection

When diagnosing result mapping, inspect the statement's result maps:

```java
statement.getResultMaps().forEach(resultMap -> {
    System.out.println("resultMapId=" + resultMap.getId());
    System.out.println("resultType=" + resultMap.getType().getName());
});
```

An explicit `resultMap` or custom `TypeHandler` can govern behavior that global auto-mapping settings cannot explain. After checking metadata, still verify the actual Java values produced.

## 7. Inspecting Dynamic SQL Output with BoundSql

XML declaration:

```xml
<select id="search" resultType="example.CustomerRow">
    SELECT id, email
    FROM customers
    <where>
        tenant_id = #{tenantId}
        <if test="status != null and status != ''">
            AND status = #{status}
        </if>
    </where>
    ORDER BY id
</select>
```

To see which SQL a specific invocation generates:

```java
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("status", "ACTIVE");

BoundSql boundSql = statement.getBoundSql(parameters);
System.out.println(boundSql.getSql());

int position = 1;
for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    System.out.println(position++ + ": " + mapping.getProperty());
}
```

For `search` above, the SQL effectively is:

```sql
SELECT id, email
FROM customers
WHERE tenant_id = ? AND status = ?
ORDER BY id
```

If `status = null`, the status condition and its parameter mapping are omitted. Reading XML alone does not tell you which branches appeared in a slow or misbehaving call.

### Limitations of This Check

- Calling `getBoundSql` directly requires assembling a parameter object whose structure and keys match what the statement expects.
- It does not perform all parameter-wrapping steps that a Mapper proxy does in every situation.
- Values from `foreach` or `bind` may live in additional parameters or related binding structures; do not inspect only the root parameter object and assume parameters are missing.
- Valid generated SQL and parameter mappings do not prove the DBMS will accept the SQL.
- If a plugin rewrites SQL during execution, a `BoundSql` built outside that execution chain may not reflect the plugin's changes.

The example prints SQL with placeholders and uses bound data. In queries containing `${...}` text interpolation, the output SQL can still contain sensitive data. Filter and mask logged SQL according to the actual statement.

## 8. Verifying the Actual DataSource and Connection

A URL property does not prove the active operation's connection targets the expected endpoint. The DataSource may be a wrapper, a routing source, or supplied outside MyBatis.

In plain MyBatis, you can inspect the connection from a test session:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;

try (SqlSession session = factory.openSession(false)) {
    Connection connection = session.getConnection();
    DatabaseMetaData metadata = connection.getMetaData();

    System.out.println("databaseProduct="
        + metadata.getDatabaseProductName());
    System.out.println("databaseVersion="
        + metadata.getDatabaseProductVersion());
    System.out.println("driverName=" + metadata.getDriverName());
    System.out.println("driverVersion=" + metadata.getDriverVersion());
    System.out.println("autoCommit=" + connection.getAutoCommit());
    System.out.println("readOnly=" + connection.isReadOnly());
    System.out.println("isolation=" + connection.getTransactionIsolation());
}
```

Do not wrap the session-managed connection in its own separate closing `try` block here. Close the session according to resource ownership so you do not return the connection to the pool while the session is still using it.

### 8.1. Checking Endpoint and Schema Carefully

`DatabaseMetaData.getURL()`, catalog, or schema can help identify the connection target, yet should not be printed raw into shared logs. URLs can contain sensitive details, and drivers do not all expose every detail uniformly.

Build checks that report only approved database or schema labels. When using a probe query for current database/schema, pick syntax compatible with your DBMS.

Product metadata such as PostgreSQL cannot distinguish two separate PostgreSQL databases. You need evidence tied to the actual endpoint or an organization-approved environment identifier.

### 8.2. Timing Matters for Accurate State

A connection borrowed directly from a pool can have a different `autoCommit` state than after a session or transaction manager starts a transaction.

When diagnosing Spring transactions, inspect inside the managed transaction scope and on the resource enlisted in that transaction. Never open a separate standalone session and use its state to draw conclusions about a Spring transaction running elsewhere.

Similarly, `readOnly=true` can be a hint whose enforcement depends on the manager, driver, and DBMS. Never rely solely on that flag as proof that all writes are blocked.

## 9. Default Executor Differs from Session-Opening Choice

Suppose:

```java
configuration.setDefaultExecutorType(ExecutorType.SIMPLE);
```

The application can still open a session with:

```java
try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
    // Operations here use this session's BATCH choice.
}
```

`getDefaultExecutorType()` still reports the default in `Configuration`; it does not turn into a report of which executor every open session used.

To explain batch behavior, verify:

- Which option created the session or template.
- Whether operations actually executed through that session.
- When flush occurred and at which stage errors appeared.
- Whether the driver and SQL support the expected execution behavior.

Never interpret immediate return values from batch calls the same way as `SIMPLE` updates unless you understand batch semantics. Effective configuration must be read alongside the API semantics in use.

In Spring integration, verify the template's executor choice and its relationship with transactions in integration config rather than inferring from a single core setting.

## 10. Proving Behavior with Controlled Checks

### 10.1. Underscore-to-CamelCase Auto-Mapping

Suppose a JavaBean has property `displayName` with proper getter/setter and test data has a non-null value:

```xml
<select id="findDisplayName" resultType="example.CustomerNameRow">
    SELECT display_name
    FROM customers
    WHERE id = #{id}
</select>
```

The check should:

1. Use the factory being verified.
2. Read `isMapUnderscoreToCamelCase()` and `getAutoMappingBehavior()`.
3. Confirm the query does not use alias `displayName` or an explicit result map masking the setting under test.
4. Call the Mapper on a known record.
5. Verify `displayName` receives the expected value.

If the query uses `SELECT display_name AS displayName`, a passing result does not prove the underscore setting made any difference, because SQL already renamed the column to match the property.

### 10.2. Rolling Back a Unit of Work

To prove transaction behavior:

```text
Prepare isolated test key
    → open unit of work
    → write data
    → trigger intentional error before commit
    → roll back and end session/transaction
    → read back using a new session
    → confirm unexpected data does not exist
```

Reading data back inside the same write session does not prove data committed. A transaction can see its own uncommitted writes.

In Spring, the exception must pass through the transaction proxy and match configured rollback rules. A `try/catch` swallowing exceptions can produce behavior different from "every exception rolls back."

### 10.3. Local Cache and Second-Level Cache

To verify whether a query hits the database, observe JDBC execution counts or equivalent evidence alongside session/transaction context.

| Question | Additional Facts Needed |
|---|---|
| Why do two reads emit only one SQL? | Same session, identical parameters, and local cache? |
| Why does `cacheEnabled=true` still query DB? | Does Mapper declare `<cache/>`, does statement use cache, was cache flushed? |
| Why does a new session still see stale results? | Are second-level cache, read replica, transaction isolation, or external caches involved? |

Looking only at `cacheEnabled` cannot distinguish local cache from second-level cache. Tests must specify which cache layer is being tested and include a controlled data-refresh event.

### 10.4. Timeout and Fetch Size

A timeout test needs controlled statements and test conditions without holding locks or overloading shared data sources. Interpret results alongside the exact timeout type: pool wait, network, statement, or transaction.

For fetch size, inspect driver behavior and how the application consumes rows. Receiving a complete Java list does not prove fetch size had no effect; the app may simply collect all batches into one list.

## 11. Observing Logging and Plugins in the Proper Scope

SQL logs can reveal the running statement, timing, parameters, and row counts depending on logging implementation and level. However:

- Seeing no SQL can stem from log level, caching, or another execution path—not proof the query did not run.
- Seeing an SQL line does not prove commit succeeded.
- Elapsed time may include connection wait, locks, network, and mapping.
- Parameter logs can expose secrets or personal data.

If plugins intercept statements, pagination, tenancy, or timeouts, observe after plugins have applied their modifications. Snapshots of `Configuration` or self-constructed `BoundSql` may only show the pre-plugin state.

Do not add an SQL-modifying plugin just to print configuration when metadata APIs already suffice. Diagnostic tools should minimize altering the behavior of the system under inspection.

## 12. Applying This in Spring Boot

In Boot, configuration can originate from multiple sources and be wired by integration into `SqlSessionFactoryBean`, `Configuration`, DataSource, or templates. Inspect the resulting objects built after that wiring.

A useful sequence:

1. Identify which template/factory a Mapper bean uses.
2. Obtain `Configuration` from that exact factory after initialization.
3. Inspect the `MappedStatement` of the problematic method.
4. Inspect the DataSource attached to the factory, including wrappers if present.
5. Check within the request's actual transaction or routing context.
6. Correlate with observed SQL and runtime behavior.

If using a MyBatis config file alongside other integration properties, check how your integration version handles that combination. Never assume all sources merge or prioritize under the same `<properties>` rules as MyBatis core.

Application-defined customizers or beans can also alter or suppress auto-configuration. Values in config files are just inputs; the post-startup factory and DataSource are what you must inspect.

Never create a standalone session to "test Spring" and treat it as proof for a Spring-managed template. Verification must traverse the relevant execution path.

## 13. Workflow for Diagnosing a Specific Issue

Suppose a report states: "mapUnderscoreToCamelCase is enabled yet displayName is still null."

### Step 1: Identify the Call

Record the Mapper method, statement ID, factory, and test dataset. Avoid starting by grepping for the setting name and editing every file.

### Step 2: Read Runtime State

Check the setting getter on that factory. If the value differs from expected, trace file loading, merging, and customizers.

If the getter is right, stop tweaking the same setting elsewhere. Move on to inspect the statement and concrete mapping.

### Step 3: Inspect SQL and Source Result

Inspect `BoundSql` for appropriate parameters, actual returned columns, column names/labels, and non-null source values. Verify whether the query returns any rows at all.

### Step 4: Inspect Target Object

Check `resultType`, `resultMap`, setters/constructors, property types, and whether a local setting disabled or altered auto-mapping.

### Step 5: Run a Minimal Reproducer

Pick a known record, select only relevant columns, and invoke through the same path as the real app. Inspect the resulting object property directly.

### Step 6: Document an Evidence-Backed Conclusion

Example:

```text
Factory customerFactory has mapUnderscoreToCamelCase=true.
Statement findDisplayName uses an explicit resultMap that does not map
column display_name to property displayName as intended.
Test run on prepared record reproduces the missing value.
```

A strong conclusion pinpoints the fault and reproduction conditions. "MyBatis ignores configuration" is too broad until you trace across these levels.

## 14. Quick Reference Table

| What to Verify | Evidence to Use |
|---|---|
| Global setting was loaded | Getter on `Configuration` of the right factory |
| Which property won after merge | Variables map paired with source labels recorded at startup |
| Mapper interface is registered | `Configuration.hasMapper(...)` |
| Statement exists and its origin | `hasStatement`, `getMappedStatement`, `getResource` |
| Statement timeout/fetch size | Statement metadata, global defaults, JDBC preparation path |
| Exact SQL generated by dynamic SQL | `BoundSql` with matching parameters, accounting for plugins |
| Which target is connected | Metadata and allowed probe query on the active connection |
| Which executor is selected | Where the session opens or active template configuration |
| Mapping produces right results | Controlled data test and Java object inspection |
| Rollback works properly | Trigger error inside the right transaction, finish, read in new session |
| Cache avoids JDBC | Observe execution in defined session/cache context |
| Config change took effect after deploy | New runtime snapshot with artifact and matching check |

Never mutate a `Configuration` actively shared across threads just to "see if a change works." When configuration must change, use the initialization flow or a designed reload mechanism with proper resource management.

## 15. Self-Check

1. Why does building a new factory from an edited XML file not prove live requests use the new config?
2. `getDefaultExecutorType()` returns `SIMPLE`, yet a job runs in batch mode. Is MyBatis necessarily broken?
3. Why is `defaultStatementTimeout=10` insufficient to conclude every SQL statement cancels at exactly 10 seconds?
4. An explicit `resultMap` maps `display_name` properly. Does that prove underscore-to-camelCase is active?
5. When `BoundSql` looks right yet executed SQL differs, what other layer should you inspect?
6. Why is reading `autoCommit` from an out-of-transaction connection insufficient to draw conclusions about Spring transactions?
7. Does `cacheEnabled=true` prove a specific Mapper uses second-level cache?

### Suggested Answers

1. The newly built factory may not be the instance serving Mappers on live requests; verify the active factory in use.
2. No. A session or template may explicitly specify `BATCH` overriding the default.
3. Per-statement overrides, transaction timeouts, and driver/DBMS behavior also apply; timeout types also differ.
4. No. The explicit result map already supplies the mapping rule, so it does not isolate the effect of the auto-mapping setting.
5. Plugins/interceptors and observation points along JDBC preparation, binding, and execution.
6. Connection state depends on timing, session, and transaction manager; inspect the resource participating in the target transaction.
7. No. Check whether the Mapper declares a cache, statement settings, and actual behavioral evidence.

Configuration only matters in practice when traced to the active objects and live invocations. Starting from the factory, verifying metadata level by level, and running a clear test separates config-loading errors, SQL errors, mapping errors, and driver or DBMS behavior differences.