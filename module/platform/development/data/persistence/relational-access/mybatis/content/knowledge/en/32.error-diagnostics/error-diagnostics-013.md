# Isolating Errors Across Driver, SQL, Configuration, and Java Model

A mapper call can fail at many points: failing to open a connection, missing a statement, invalid SQL, failing to bind a parameter, or failing to convert a column into a Java property. The outermost exception usually states only what MyBatis was doing; it is rarely enough to conclude which component needs fixing.

Effective diagnosis identifies the **last boundary that succeeded** and the **first boundary that failed**, then runs a small test changing only one factor. Only from there do you classify whether the cause belongs to the JDBC driver, SQL, MyBatis configuration, or Java model.

This lesson in the **Error Diagnostics** chapter of **MYBATIS** synthesizes a workflow applicable across mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, and Spring Boot integration. The goal is to find the right thing to fix using execution evidence rather than tweaking settings until the error temporarily vanishes.

## 1. Four cause groups are not four isolated boxes

First, distinguish the scope of each group:

| Group | Typical scope | Examples |
|---|---|---|
| Driver and JDBC | Driver loading, JDBC communication, type support, conversion behavior, protocol | Driver rejects URL or does not support binding a given type |
| SQL and database | Syntax, schema, object names, privileges, query predicates, data, constraints | Wrong column name, missing privilege, unique constraint violation |
| Configuration | Creating datasources, factories, scanning mappers, loading XML, aliases, handlers, plugins, settings | Mapper XML omitted from package or bound to wrong factory |
| Java model and mapping contract | Parameter names, properties, constructors, return types, object shapes | XML reads nonexistent property or mapper expects one result yet gets many |

A single error can span multiple groups. For instance:

- `jdbcTypeForNull=OTHER` is configuration; the driver may reject that type for a specific parameter.
- SQL returns `VARCHAR` while `resultMap` requests numeric conversion; the cause is the contract between SQL and the Java model.
- A mapper has valid SQL yet attaches to a datasource with the wrong schema; configuration causes valid SQL to fail in the actual environment.

Classification therefore guides choosing the next test, not forcing every exception into a single rigid label.

## 2. Tracing the path of a call

```mermaid
flowchart TD
    A[Initialize config and load mappers] --> B[Select statement and resolve parameters]
    B --> C[Build dynamic SQL and BoundSql]
    C --> D[Acquire connection]
    D --> E[Prepare JDBC statement]
    E --> F[Bind parameters]
    F --> G[Execute SQL]
    G --> H[Read ResultSet]
    H --> I[Map into Java model]
    I --> J[Verify and return result per mapper contract]
```

This is a diagnostic model; exact ordering can vary with executors, caches, plugins, and statement types. For example, a cache hit can keep a query from reaching JDBC at all.

The question at every step is: **is there evidence this step succeeded?**

- If the application failed to build `SqlSessionFactory`, there is no basis yet to investigate a runtime SQL syntax error.
- If SQL ran and returned columns yet Java received wrong values, focus on result metadata, handlers, and mappings.
- If the failure occurred during binding, editing setters on the result object is usually irrelevant.

## 3. Reading exceptions along the cause chain

Spring applications may wrap MyBatis errors in an integration exception or a `DataAccessException`. The outer layer supplies context, yet you must read down to the specific cause.

An illustrative chain:

```text
Spring integration layer exception
  -> PersistenceException or another MyBatis exception
      -> TypeException: Error setting null for parameter #1
          -> SQLException from driver
```

Another example:

```text
Spring integration layer exception
  -> ReflectionException
      -> No getter found for property requested by XML
```

Both failures occur when calling a mapper, yet the fixes required differ completely.

### 3.1 Information to collect

| Fact | What it is used for |
|---|---|
| Statement ID | Pinpoints the exact namespace and mapper statement |
| Reported failing stage | Separates SQL generation, binding, execution, and result reading |
| Root exception and specific message | Identifies the failed operation |
| Actual SQL after dynamic processing | Compares against the input that caused the failure |
| Parameter types, order, and needed values | Reproduces the exact binding behavior |
| Actual datasource, database, schema, and account | Avoids testing against the wrong environment |
| Running versions of MyBatis, integration libs, driver, and Java | Uncovers environment drift |

Do not log entire object graphs or sensitive data just to have more logs. Retain sufficient evidence for the error under investigation while following application logging practices.

### 3.2 SQLException also carries a nextException chain

Besides `Throwable.getCause()`, `SQLException` exposes `getSQLState()`, `getErrorCode()`, and `getNextException()`. This matters especially for batch errors, where a general exception accompanies specifics about an individual command.

Common SQLState groups:

| SQLState prefix | Initial classification hint |
|---|---|
| `08` | Connection-related error |
| `22` | Data error or data conversion error |
| `23` | Integrity constraint violation |
| `28` | Authentication error |
| `40` | Transaction rolled back, potentially contention-related |
| `42` | Syntax error or access rule violation, possibly including privileges |

These are hints, not final conclusions. A driver may omit SQLState or use proprietary codes. Vendor error codes must be interpreted using the database engine in use, never another database's error table.

## 4. First step: confirm exact artifact and environment

Before changing code, confirm the failure comes from the expected application build and configuration:

- Are the Java mapper and XML in the artifact from the same build?
- Is the XML file actually packaged onto the classpath?
- Does the active profile select a different datasource?
- Which factory does the mapper belong to if multiple datasources exist?
- Does the runtime driver match the driver declared by the project or used in tests?
- Are the database, default schema, and application account privileges right?

An edited XML file in source directories does not prove the running build loaded it. Likewise, SQL succeeding under an admin account does not prove the application account has sufficient privileges.

With multiple `SqlSessionFactory` instances, each factory can have distinct `Configuration`, mappers, plugins, and handlers. Verify the failing mapper's actual factory before toggling a global setting in a config file that factory does not even read.

## 5. Isolating configuration errors before investigating SQL

### 5.1 Statement not found

Messages may resemble:

```text
Invalid bound statement (not found):
example.persistence.UserMapper.findById
```

Checklist:

1. Was the XML loaded?
2. Does `namespace` match the mapper interface's fully qualified name?
3. Does statement `id` match the invoked method?
4. Was the Mapper scanned and wired into the right factory?
5. Do resource paths match the effective `mapper-locations` configuration?

At this stage, the database may never have received SQL. Running the SQL in a database admin tool does not verify MyBatis registered the statement.

In diagnostic code or tests, inspect the active configuration:

```java
String statementId = "example.persistence.UserMapper.findById";

boolean registered = sqlSessionFactory
        .getConfiguration()
        .hasStatement(statementId);
```

`registered=true` confirms only that the statement exists in that factory. It does not confirm SQL, parameters, or mappings are right.

### 5.2 XML fails to parse

XML errors, missing type aliases, invalid `resultMap` references, or invalid configuration typically appear while building the factory or loading mappers.

Read the resource name and location reported by the parser. Do not pivot to the JDBC driver when the specific cause is an unclosed XML tag or a Java class not found.

If a new handler or plugin configuration was the latest change, inspect that configuration first. Having the driver in dependencies does not explain a class-loading or alias-resolution failure at startup.

## 6. Isolating driver and connectivity

### 6.1 Distinguishing driver loading from connection failures

| Symptom | Causes to inspect |
|---|---|
| `ClassNotFoundException` for driver class | Misspelled class name or driver absent from runtime classpath |
| `No suitable driver` | Malformed URL, driver not loaded, or driver does not recognize URL |
| Authentication error | Username, password, auth mechanism, or database policy |
| TLS or certificate error | Connection settings and server security requirements |
| Timeout opening connection | Network, host, port, server, or resource limits |
| Timeout waiting for pool connection | Pool exhausted, connections held too long, or database unable to keep up |

A pool timeout does not by itself prove the driver is buggy. All connections may simply be held open by long transactions. Conversely, successful pool creation does not prove every database connection attempt will succeed.

### 6.2 Inspecting metadata on the actual connection

In a test environment or appropriate diagnostic session, metadata confirms the active database and driver:

```java
DatabaseMetaData metadata = connection.getMetaData();

String databaseName = metadata.getDatabaseProductName();
String databaseVersion = metadata.getDatabaseProductVersion();
String driverName = metadata.getDriverName();
String driverVersion = metadata.getDriverVersion();
```

`DatabaseMetaData` comes from `java.sql`. You do not need to log URLs containing sensitive values just to confirm the driver name.

If metadata differs from expectations, fix assumptions about the environment first. Adjusting SQL for a different dialect than the one actually running complicates the problem.

## 7. Testing SQL and binding at the JDBC layer

A minimal JDBC probe separates MyBatis from the execution path under investigation. However, the probe is meaningful only when using the same database, driver, account, and matching parameter types.

Example reading a text column using a caller-supplied connection:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcProbe {

    private JdbcProbe() {
    }

    public static String loadDisplayName(
            Connection connection,
            long userId) throws SQLException {
        String sql = "SELECT display_name FROM app_user WHERE id = ?";

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setLong(1, userId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return null;
                }
                return resultSet.getString("display_name");
            }
        }
    }
}
```

The method closes the statement and result set it creates, without closing the passed-in connection. Connection lifecycle remains owned by the caller, especially when managed by a transaction or session.

### Interpreting probe results

| Outcome | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Cannot open connection | Investigate connectivity, datasource, or driver | No evidence of a `resultMap` bug |
| Prepare or execute fails with same SQL | Error lies within what JDBC/database reproduced | Not certain driver is at fault; SQL or privileges may be wrong |
| JDBC reads right data yet mapper fails | Focus on MyBatis config, binding differences, handlers, or mappings | Does not rule out driver issues on untested columns |
| Simplified SQL runs cleanly | The simplified portion works | Does not prove the full SQL works |

If the probe uses literals instead of placeholders, it does not accurately reproduce how the driver handles parameters. If the bug involves null or temporal types, use the exact same values and bind types.

### SQL tool works while application still fails

Check these differences:

- The tool uses a different account or default schema.
- Application SQL was altered by dynamic SQL or plugins.
- The tool embeds literals, whereas the application uses prepared statements.
- Transactions see different data states.
- Session settings, timezones, or object resolution rules differ.
- The tool only displays values, whereas the application converts values into specific Java types.

Success in an SQL client is helpful evidence, provided you know precisely what it verified.

## 8. Inspecting actual SQL rather than only reading XML templates

The XML below is a template, not a static SQL string:

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    <where>
        <if test="status != null">
            status = #{status}
        </if>
        <if test="ownerId != null">
            AND owner_id = #{ownerId}
        </if>
    </where>
</select>
```

Different inputs generate different predicates. When diagnosing, inspect the SQL after MyBatis applies `if`, `choose`, `foreach`, and `include` fragments.

Bugs that often surface only on one branch:

- An empty list produces an invalid `IN` clause.
- All update fields are skipped, leaving `UPDATE` without assignments.
- One branch references a column absent from the current schema.
- An identifying predicate is skipped, causing a query to return multiple results.
- Parentheses in `AND`/`OR` combinations mismatch intent.

`BoundSql` helps observe a statement's SQL and parameter mappings in tests. However, if plugins rewrite SQL after that observation point, inspect plugin effects as well before treating that string as the final SQL sent to JDBC.

## 9. Isolating the Java parameter model

### 9.1 Parameter names are not column names

Mapper:

```java
User findById(@Param("userId") Long id);
```

SQL must use the name exposed via the annotation:

```xml
WHERE id = #{userId,jdbcType=BIGINT}
```

`#{id}` is not valid merely because the column is `id` or the Java variable is `id`. With multiple arguments, compilation metadata and annotations also dictate the shape of the parameter map MyBatis builds.

`Parameter not found` is normally evidence of a parameter contract issue, not a database SQL syntax error.

### 9.2 Properties must exist at the right nesting level

If a method takes:

```java
List<User> search(@Param("filter") UserFilter filter);
```

paths can look like `#{filter.status}`. If a method takes a single POJO without annotations, properties are typically accessed at the root, like `#{status}`.

Getter errors can arise from wrong path nesting rather than needing a new getter. Before modifying a DTO, verify whether XML accidentally added or omitted a parameter wrapper level.

### 9.3 Do values have the right types and semantics?

Questions to verify:

- Is a string being passed to a numeric column?
- Is a mandatory ID being passed as null?
- Are nullable columns modeled with wrapper types instead of primitives where needed?
- Do temporal values pass through matching handlers?
- Is an input map missing a key, silently yielding null?

Do not use `String.valueOf` or stringify values just to silence type errors. That can push conversions onto the database, alter query semantics, or break on other inputs.

## 10. Isolating the result model and resultMap

Once JDBC executes and reads rows, compare column names, aliases, Java types, and object construction.

Example SQL:

```sql
SELECT id AS user_id, display_name
FROM app_user
WHERE id = ?;
```

Java model:

```java
package example.domain;

public class UserView {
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

Explicit mapping:

```xml
<resultMap id="userViewMap" type="example.domain.UserView">
    <id property="id" column="user_id"/>
    <result property="displayName" column="display_name"/>
</resultMap>

<select id="findViewById" resultMap="userViewMap">
    SELECT id AS user_id, display_name
    FROM app_user
    WHERE id = #{userId,jdbcType=BIGINT}
</select>
```

Here `column` is the column label in the SQL result and `property` is the Java property. Do not reverse the two sides.

### Assumptions to verify

| Assumption | How to verify |
|---|---|
| Aliases match properties | Compare column labels with auto-mapping settings or resultMap |
| Java accepts that data type | Read value via JDBC and matching handler |
| Object can be instantiated | Check constructors and constructor mapping setup if needed |
| Properties can be assigned | Check the model and MyBatis access mechanism used |
| One-to-many relations map properly | Check root keys, collections, and child identity columns |
| Return type matches result cardinality | Distinguish single objects from lists, maps, and cursors |

`mapUnderscoreToCamelCase` helps one naming convention, yet does not resolve every difference. For example, `user_id` maps under that rule to `userId`, not automatically to `id` in every model.

### No exception does not prove mapping is right

Some mapping mismatches leave properties null or at defaults instead of failing immediately. Tests must assert important values and collection shapes, not merely that methods throw no exceptions.

A diagnostic mapper returning `List<Map<String, Object>>` can be used in tests to inspect raw columns before domain mapping. Yet that test alters the data-conversion path; it does not prove a custom `TypeHandler` or the original model's constructor mapping works.

## 11. Checking TypeHandlers when faults sit between JDBC and Java

A `TypeHandler` can participate in both input binding and output reading. Therefore, identify which direction is failing.

| Stage | What to inspect |
|---|---|
| Non-null bind | Was the right handler picked, which JDBC setter did it call, is the value valid? |
| Null bind | Does the placeholder have `jdbcType`, what is the fallback, does the driver accept it? |
| Column read | Are column label and JDBC getter right, can the value convert to the Java type? |
| Null read | Does the handler preserve null semantics and can the model represent it? |

If swapping a custom handler for a standard type in a minimal test makes the error vanish, that signals investigating the handler and the data it processes. It does not prove the handler is buggy in every case; actual data types or registration might not match expectations.

Do not register an overly broad handler for `Object` or `String` merely to fix one specialized column if that scope affects unrelated columns. Inspect the Java type, JDBC type, and required mapping scope.

## 12. Using controlled experiments to narrow the cause

A useful narrowing sequence:

```text
1. Failing mapper call with specific input
2. Same SQL and bind types in JDBC with same driver/database
3. Same SQL mapped to a simple result structure in test
4. Re-add suspected resultMap or TypeHandler
5. Re-add relevant dynamic branches or plugins
```

Not every incident needs all five steps. Pick the step that refutes the current hypothesis at lowest cost.

Change only one factor per step and record:

- Conditions kept constant.
- Factor changed.
- Observed result.
- Conclusion allowed.
- Unchecked parts remaining.

Example:

```text
Kept constant: driver, datasource, SQL, and userId.
Changed: removed custom TypeHandler in a separate test statement.
Observed: data read cleanly using standard JDBC types.
Conclusion: focus on handler conversion or column type contract.
Not concluded: full mapper and all dynamic SQL branches are valid.
```

This record prevents turning a single "it ran" experiment into an overbroad conclusion.

## 13. When an error appears in only one environment or at one moment

### 13.1 Environment differences

Build a comparison table instead of upgrading everything at once:

| Component | Working environment | Failing environment |
|---|---|---|
| App artifact and mapper XML | Actual version | Actual version |
| MyBatis and integration libs | Actual version | Actual version |
| JDBC driver | Runtime name and version | Runtime name and version |
| Database and schema | Version, migrations | Version, migrations |
| Effective configuration | Factory, settings, plugins | Factory, settings, plugins |
| Data and privileges | Fixtures, account | Data, account |

Test a hypothesis only when you find a relevant difference. Changing driver, MyBatis, and SQL simultaneously destroys your ability to tell which factor mattered.

### 13.2 Data-dependent failures

If only specific rows fail, examine what distinguishes those rows: nulls, non-numeric strings, invalid enum values, numeric overflows beyond Java ranges, or unexpected JSON structures.

Reading a thousand rows cleanly does not rule out a conversion error on row one thousand and one.

### 13.3 Transaction, cache, or concurrency issues

Unexpected data can stem from uncommitted transactions, isolation levels, replica lag, or caching. These are hypotheses to check with real runtime context, not an excuse to clear caches blindly.

If using a new read session in a test to compare, explicitly note that transaction and session scopes changed. `useCache=false` on a statement does not disable all cache tiers, since session-local cache is a separate mechanism.

Deadlocks, lock timeouts, or concurrency rollbacks are not automatically driver bugs either. Inspect SQLState, vendor codes, transactions, and update ordering before choosing a mitigation.

## 14. Symptom matrix for choosing the next check

| Symptom | Priority boundary to investigate | First check |
|---|---|---|
| Cannot create factory | Configuration and resources | Read specific XML, class, alias, or reference error |
| Bound statement not found | Mapper registration | Verify statement in the right Configuration |
| Cannot load driver | Runtime classpath and driver config | Confirm driver class and running artifact |
| Cannot acquire connection | Datasource, network, pool, auth | Separate opening connections from waiting on pool |
| SQL syntax or missing table/column | Actual SQL and schema | Run exact SQL with right account and schema |
| Parameter name not found | Java/MyBatis parameter contract | Check `@Param`, paths, and map keys |
| Error during setNull | JDBC type and driver | Check `jdbcType` on placeholder and fallback |
| Getter or setter error | Property paths and Java model | Check properties, root objects, and mappings |
| Column data conversion error | Column type, handler, and Java type | Read column via JDBC and isolate conversion |
| TooManyResultsException | Cardinality contract and SQL | Check result count, uniqueness, and joins |
| Null result or missing properties | Mapping and data | Check aliases, column values, and result assertions |
| SQL logged yet data unchanged | Transactions, row count, data scope | Check update count, commit/rollback, and datasource |

Use this table to pick an investigation direction, not to replace reading the root cause. For example, a conversion error might be caused by SQL returning the wrong column rather than a broken Java model.

## 15. Locking in the fix with boundary-appropriate tests

Every fix needs evidence matching its root cause:

- Fixed mapper loading: test that the context or factory actually registers the needed statement.
- Fixed SQL: execute against a matching schema and dialect with the failing input branches.
- Fixed binding or handler: test null, non-null, and boundary values.
- Fixed `resultMap`: assert property values, root keys, and child collections.
- Fixed driver or datasource config: confirm runtime loads the right configuration and connects to the target driver.
- Fixed uniqueness or constraints: test both valid rows and violation cases.

Mocking a mapper only tests caller code; it tests neither SQL, JDBC binding, nor mappings. Conversely, a MyBatis-free JDBC probe does not verify XML registration or Java mapping. Pick tools matching the boundary you need to prove.

Once isolated, phrase conclusions specifically: "the second placeholder binds null as type OTHER which the driver rejects", or "the statement is missing from this datasource's factory". Such statements specify both where to fix and what to verify afterward—far more useful than calling it a generic "MyBatis error".