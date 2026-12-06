# Configuring Execution with @Options

`@Select`, `@Insert`, `@Update`, and `@Delete` describe the SQL a Mapper will run. `@Options` adds metadata for how MyBatis executes that statement: which JDBC statement type to use, how to set timeouts or fetch sizes, whether to retrieve generated keys, and which cache policy to apply.

Valid SQL can still execute improperly if configured incorrectly. For example, `fetchSize` does not limit row count like `LIMIT`; `useCache = false` does not disable all caches; and an ID assigned after INSERT does not prove the transaction has committed. Understanding the exact scope of each option avoids those assumptions.

This lesson uses Java 17 and annotations from `org.apache.ibatis.annotations`. Some options exhibit behavior dependent on the JDBC driver, database engine, or MyBatis version; examples should be tested against the application's actual configuration.

## 1. Where Does @Options Sit in the Execution Flow?

```java
@Select("SELECT id, email FROM app_account WHERE id = #{id}")
@Options(timeout = 5, fetchSize = 100)
AccountRow findById(@Param("id") Long id);
```

Here:

- `@Select` provides the SQL content.
- `@Param` names the bound parameter.
- `@Options` configures the statement attached to that method.
- Return type and result mapping decide how data converts to Java.

```mermaid
flowchart LR
    A[Mapper method] --> B[SQL and parameters]
    A --> C[Statement options]
    B --> D[JDBC Statement]
    C --> D
    D --> E[JDBC driver and database]
    E --> F[Results or affected row count]
```

`@Options` does not open transactions, does not choose the `ExecutorType` of `SqlSession`, does not spawn threads, and does not replace connection pool configuration.

The example can be declared in a mapper registered via plain MyBatis, `@Mapper`, or `@MapperScan`, depending on integration style. The annotation takes effect only when the method runs through a MyBatis-managed mapper proxy.

## 2. Main Attributes

| Attribute | Role | Annotation Default Value |
| --- | --- | --- |
| `statementType` | Chooses `STATEMENT`, `PREPARED`, or `CALLABLE` | `PREPARED` |
| `resultSetType` | Requests ResultSet behavior, such as forward-only | `DEFAULT` |
| `fetchSize` | Hint for how many rows the driver fetches per batch | `-1` |
| `timeout` | Statement timeout, in seconds | `-1` |
| `useCache` | Allows read statements to use second-level cache when configured | `true` |
| `flushCache` | Specifies whether running the statement invalidates cache | `DEFAULT` |
| `useGeneratedKeys` | Enables retrieving generated keys via JDBC | `false` |
| `keyProperty` | Java property receiving the generated key | Empty string |
| `keyColumn` | Key column on the database side | Empty string |
| `resultSets` | Names result sets for multi-result-set configurations | Empty string |
| `databaseId` | Selects annotation configuration by database ID in supported versions | Empty string |

Distinguish the default value declared on the annotation from the effective value when MyBatis combines it with global settings and the statement type.

For instance, `timeout = -1` does not mean the statement is limited to minus one second; normally it means no custom timeout is set at the annotation level so lower-layer defaults apply. `resultSetType = DEFAULT` does not request a JDBC ResultSet type named DEFAULT.

### The presence of @Options can change defaults

Do not assume an omitted attribute always inherits global configuration. Java annotations always supply default values for every attribute.

A notable case is generated keys: without `@Options`, MyBatis can apply the global `useGeneratedKeys` setting for INSERTs. Once `@Options` is present, the annotation's `useGeneratedKeys` value is `false` if omitted. Thus, adding `@Options(timeout = 5)` to an INSERT can change key-retrieval behavior compared to before.

If an INSERT needs generated keys, state that contract explicitly alongside other options:

```java
@Options(
    timeout = 5,
    useGeneratedKeys = true,
    keyProperty = "id",
    keyColumn = "id"
)
```

## 3. statementType: How the JDBC Statement Is Created

### 3.1. PREPARED is the standard choice

```java
@Select("SELECT id, email FROM app_account WHERE email = #{email}")
@Options(statementType = StatementType.PREPARED)
AccountRow findByEmail(@Param("email") String email);
```

`StatementType` belongs to `org.apache.ibatis.mapping`.

With `PREPARED`, MyBatis uses `PreparedStatement` and binds `#{...}` values via JDBC. This is the default and fits SQL with data parameters.

Writing `PREPARED` explicitly can clarify intent, though it does not need repeating on every method if the project uses that default.

### 3.2. STATEMENT is not an optimization toggle for regular SQL

`STATEMENT` uses JDBC `Statement`. Do not switch a SQL query containing `#{...}` from `PREPARED` to `STATEMENT` expecting binding to continue working the same way. Statement mechanisms differ, and `Statement` lacks `PreparedStatement`'s parameter-binding contract.

In particular, do not swap placeholders to `${...}` to compensate. `${...}` interpolates text into SQL, whereas `#{...}` binds values. Choosing a statement type must stem from concrete technical requirements, not a guess that `STATEMENT` is always faster.

### 3.3. CALLABLE is for procedures or functions via JDBC

`CALLABLE` requests `CallableStatement`, typically used when invoking stored procedures. Parameter configuration may then require `mode=IN`, `mode=OUT`, or `mode=INOUT` along with an appropriate `jdbcType`.

Setting `statementType = CALLABLE` alone does not declare OUT parameters, fix procedure call syntax, or map multiple result sets. You must design the call SQL, parameter mapping, and result mapping according to the JDBC driver in use.

For OUT parameters, the receiving object must allow assignment appropriately; an immutable record does not automatically act as a mutable container for OUT parameters.

## 4. resultSetType: Result Traversal Characteristics

Common options:

| Value | General Meaning |
| --- | --- |
| `DEFAULT` | Imposes no custom setting at the annotation level; MyBatis applies its default resolution |
| `FORWARD_ONLY` | Traverses results forward only |
| `SCROLL_INSENSITIVE` | Requests a scrollable ResultSet, typically insensitive to data changes after creation |
| `SCROLL_SENSITIVE` | Requests a scrollable ResultSet sensitive to changes as supported by the driver |

Example:

```java
@Select("SELECT id, email FROM app_account ORDER BY id")
@Options(
    resultSetType = ResultSetType.FORWARD_ONLY,
    fetchSize = 200
)
List<AccountRow> findAllOrdered();
```

`ResultSetType` belongs to `org.apache.ibatis.mapping`.

Actual support varies across drivers. Do not pick a scrollable type just to be "safer"; it may be unsupported or cause more data to be buffered client-side.

ResultSet type does not replace `ORDER BY`. `FORWARD_ONLY` only dictates traversal direction; it does not guarantee rows arrive in a stable order.

## 5. fetchSize Is a Hint to the Driver

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE id > #{afterId}
    ORDER BY id
    """)
@Options(fetchSize = 500)
List<AccountRow> findAfter(@Param("afterId") Long afterId);
```

`fetchSize = 500` does not mean the method returns at most 500 rows. The SQL above can still return millions of rows if conditions match. That value is a hint telling the driver how to fetch data from the database.

Distinguish three mechanisms:

| Mechanism | What It Controls |
| --- | --- |
| `fetchSize` | How the driver fetches or buffers rows, if the driver honors the hint |
| `LIMIT`, `FETCH FIRST`, or dialect equivalent | How many rows SQL is permitted to return |
| `Cursor` or `ResultHandler` | How the application consumes results without necessarily materializing a whole List |

If a mapper returns `List<AccountRow>`, MyBatis still builds the full list of returned objects. Tuning fetch size can affect JDBC buffering or round-trip fetches, but it does not make the result list's memory constant.

### Combining with Cursor

```java
@Select("SELECT id, email FROM app_account ORDER BY id")
@Options(
    fetchSize = 500,
    resultSetType = ResultSetType.FORWARD_ONLY
)
Cursor<AccountRow> scanAll();
```

`Cursor` belongs to `org.apache.ibatis.cursor`. With plain MyBatis:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    try (Cursor<AccountRow> cursor = mapper.scanAll()) {
        for (AccountRow row : cursor) {
            exportRow(row);
        }
    }
}
```

You must consume the cursor while the session and related resources remain open. Returning a cursor outside a scope that closes the session is not valid streaming.

Some drivers fetch rows incrementally only under extra conditions such as connection parameters, transaction state, or an appropriate cursor mode. Measure on the deployment driver rather than treating a positive fetch size as a guarantee of streaming.

Special negative values used by certain drivers are vendor-specific conventions. Do not carry such a value over to another database engine without checking documentation and actual behavior.

## 6. timeout Is Measured in Seconds

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE enabled = #{enabled}
    ORDER BY id
    """)
@Options(timeout = 3)
List<AccountRow> findEnabled(@Param("enabled") boolean enabled);
```

`timeout = 3` requests a JDBC-level statement timeout of three seconds, as supported by the driver. It does not mean the entire HTTP request is capped at three seconds.

A call can also spend time in other phases:

- Waiting to acquire a connection from the pool.
- Executing SQL, waiting on locks, or waiting on database resources.
- Transferring and mapping results.
- Processing data in Java after the query.

Connection pool, socket, transaction, and statement timeouts each have distinct roles. A transaction timeout can also constrain how long a statement is allowed to run, depending on the integration mechanism.

If a statement times out, the application must handle the exception and transaction state according to the active mechanism. `@Options(timeout = ...)` is not a standalone guarantee that prior changes in the transaction rolled back.

Do not use increasing timeout as a substitute for inspecting execution plans, indexes, scanned row counts, and filter predicates. Timeout states an operational limit; it does not make the query more efficient.

## 7. useCache: Only One Part of the Caching System

```java
@Select("SELECT id, email FROM app_account WHERE id = #{id}")
@Options(useCache = false)
AccountRow findByIdWithoutSecondLevelCache(@Param("id") Long id);
```

`useCache = false` does not mean "bypass every cache and always re-read from the database". MyBatis has at least two scopes to distinguish:

| Scope | Characteristics | Relationship to useCache |
| --- | --- | --- |
| Local cache | Bound to `SqlSession`, affected by `localCacheScope` and cache-clearing actions | Not disabled solely by `useCache = false` |
| Second-level cache | Scoped by namespace or cache reference configuration; must be enabled properly | Read statements can participate when `useCache = true` |

For second-level cache to take effect, the namespace must have a cache or cache-ref configured, global caching must allow it, and the transaction must reach an appropriate state. Setting `useCache = true` on a SELECT alone does not create a cache.

If a requirement demands that a read observe current data, evaluate local cache, second-level cache, the active session, and database transaction isolation together. Even a query actually sent to the database still sees a snapshot determined by transaction isolation.

Do not automatically assume a stale read comes from result mapping. Check SQL logs to see whether the statement executed or whether the result came from a cache scope.

## 8. flushCache Controls Cache Invalidation

`flushCache` uses the `Options.FlushCachePolicy` enum:

| Value | Interpretation |
| --- | --- |
| `DEFAULT` | Uses the default policy for the statement type |
| `TRUE` | Requests flushing cache when the statement executes per MyBatis mechanics |
| `FALSE` | Does not request a flush from this statement's policy |

The usual defaults are that SELECT does not request a flush, while INSERT, UPDATE, and DELETE do. Where second-level cache is active, this policy lets write statements invalidate cached reads in the relevant scope.

A SELECT that needs to force cache clearing can declare:

```java
@Select("SELECT id, email FROM app_account WHERE id = #{id}")
@Options(
    useCache = false,
    flushCache = Options.FlushCachePolicy.TRUE
)
AccountRow reloadById(@Param("id") Long id);
```

This snippet expresses two separate intents: skip second-level cache for this read statement, and request cache flushing under statement mechanics. Still, reading obeys transaction snapshots and database capabilities.

### Be careful when disabling flush on write statements

```java
@Update("UPDATE app_account SET email = #{email} WHERE id = #{id}")
@Options(flushCache = Options.FlushCachePolicy.FALSE)
int updateEmail(
        @Param("id") Long id,
        @Param("email") String email);
```

If related SELECTs use second-level cache, explicitly disabling flush can leave stale data served. Only do so with a clear cache-synchronization design and tests proving correct behavior.

Furthermore, MyBatis update paths also clear the executor's local cache. Thus, `flushCache = FALSE` should not be interpreted as a command to "keep all caches intact across every layer despite writes".

Application caches external to MyBatis, such as Redis or service-managed memory, are not cleared merely because `flushCache = TRUE`.

## 9. useGeneratedKeys, keyProperty, and keyColumn

A common use of `@Options` is capturing a key after INSERT:

```java
@Insert("""
    INSERT INTO app_account (email, display_name)
    VALUES (#{account.email}, #{account.displayName})
    """)
@Options(
    useGeneratedKeys = true,
    keyProperty = "account.id",
    keyColumn = "id"
)
int insert(@Param("account") NewAccountCommand account);
```

Parameter object:

```java
public class NewAccountCommand {
    private Long id;
    private final String email;
    private final String displayName;

    public NewAccountCommand(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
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

    public String getDisplayName() {
        return displayName;
    }
}
```

The attributes carry three distinct meanings:

- `useGeneratedKeys` asks MyBatis to use JDBC's generated keys mechanism.
- `keyProperty` is the Java property path receiving the key.
- `keyColumn` is the key column name on the database side.

Because the parameter is named `account`, the key target path is `account.id`. If a method takes a single JavaBean without `@Param`, `keyProperty = "id"` can be used alongside direct placeholders like `#{email}`.

After calling:

```java
NewAccountCommand command = new NewAccountCommand("an@example.com", "An");
int rows = mapper.insert(command);
Long id = command.getId();
```

`rows` is the affected row count under normal DML execution, not the key. The key is written into `command.id`.

### Limits to verify

1. The database must actually generate the key under the schema in use.
2. The driver must support retrieving keys for that statement form.
3. The target property must be writable and type-compatible.
4. For multi-row INSERTs or batching, verify the count and order of returned keys.
5. An object holding an ID after INSERT can still belong to an uncommitted or soon-to-be-rolled-back transaction.

For composite keys or multiple generated columns, configuration may require comma-separated property and column names; check the driver contract instead of assuming column order. If using `@SelectKey` as a key-generation or retrieval strategy, pick one clear mechanism rather than mixing both and expecting them to run in a guessed order.

In a batch executor, execution timing and generated-key assignment may be tied to batch flushing. Do not read the ID immediately after each mapper call assuming the key has already been populated.

## 10. resultSets for Multiple Result Sets

A stored procedure can return multiple ResultSets. `resultSets` supplies logical names for those result sets so mapping configuration can reference them appropriately, such as a parent set and a child set.

```java
@Options(
    statementType = StatementType.CALLABLE,
    resultSets = "accounts,profiles"
)
```

This is only execution configuration, not a complete procedure call example. Using it requires all of the following together:

- SQL calling the procedure properly.
- A driver supporting multiple result sets as used.
- Complete IN, OUT, or INOUT parameters.
- Result maps describing relationships between result sets if applicable.

`resultSets` does not split one flat list into two collections, does not guess join columns, and does not replace `@ResultMap` or XML result map definitions.

For complex multi-result-set relationships, XML usually expresses result set names, linking columns, and target types more clearly than a long cluster of annotations.

## 11. databaseId and Per-DBMS Configuration

In supported versions, the `databaseId` attribute selects an annotation configuration matching the database ID identified by MyBatis.

This value must match the database ID in configuration, typically provided via `DatabaseIdProvider` or equivalent setup. It is not a DataSource name and does not switch the active connection to another database.

Nor does `databaseId` on `@Options` rewrite SQL dialects automatically. If SQL differs across database engines, a corresponding SQL-declaration strategy is needed; options remain accompanying metadata.

When multiple annotation variants exist, verify the MyBatis version, variant selection rules, and fallback defaults for other environments. Do not guess a database ID from a product name printed in logs and expect it to match.

## 12. Combining Options by Goal

Do not put every attribute on every method. Choose options that address a concrete requirement.

| Goal | Starting Configuration to Consider | What Still Must Be Solved Separately |
| --- | --- | --- |
| Receive ID after INSERT | `useGeneratedKeys`, `keyProperty`, `keyColumn` | Schema key generation, driver support, commit, property writability |
| Cap long-running statement | `timeout` | Pool, network, and transaction timeouts, plus SQL efficiency |
| Read large result set | `fetchSize`, `FORWARD_ONLY` | Cursor or handler, session lifecycle, driver config, pagination |
| Skip second-level cache for a SELECT | `useCache = false` | Local cache and transaction snapshot |
| Invalidate cache when statement runs | `flushCache` | Namespace scope, external caches, transaction outcome |
| Call stored procedure | `CALLABLE`, possibly `resultSets` | Call syntax, parameters, and result mapping |

An export method might start with:

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE id > #{afterId}
    ORDER BY id
    """)
@Options(
    statementType = StatementType.PREPARED,
    resultSetType = ResultSetType.FORWARD_ONLY,
    fetchSize = 500,
    timeout = 30,
    useCache = false
)
Cursor<AccountRow> exportAfter(@Param("afterId") Long afterId);
```

This is a starting point to measure, not an optimal configuration for every database engine. Check connection hold time, data volume, cursor consumption, and transactional consistency needs.

If `AccountRow` is a JavaBean with matching `id` and `email` properties, MyBatis can map same-named columns automatically; if it is a record or follows different rules, add result mapping suited to the Java type and version in use.

## 13. Testing by Intended Effect

A syntactically valid annotation does not prove the driver honors it as desired. Tests should observe concrete effects.

| Option | Meaningful Verification |
| --- | --- |
| Generated keys | ID assigned to object, row re-read accurately, rollback not mistaken for commit |
| Timeout | Test query exceeding limit fails per driver and transaction expectations |
| Fetch size | Measure memory, time, and driver behavior on representative data volume |
| Cursor | Data consumed while session is open; resources closed on completion or error |
| useCache | SQL executed or skipped within each designed cache scope |
| flushCache | After write, cache-enabled readers do not observe out-of-contract stale data |
| Callable and resultSets | OUT parameters populated, all result sets read, parent-child links accurate |
| databaseId | Each environment config selects the right metadata variant |

For caching, separate same-session tests from cross-session tests so you know whether you are observing local cache or second-level cache. Also control commit boundaries, because transaction state affects publishing or invalidating cached data.

For timeouts, do not write a test expecting a Java method to finish within an ultra-tight absolute window. Cancellation precision depends on the driver; tests should verify the expected failure behavior within reasonable bounds for that environment.

For batching, check results after flush or commit, not just immediate return values from individual mapper calls.

## 14. Common Misinterpretations

| Misinterpretation | Accurate Understanding |
| --- | --- |
| `fetchSize = 100` returns only 100 rows | It is a driver fetch hint; row count is governed by SQL and reading method |
| `useCache = false` always reads fresh from DB | Does not disable local cache; transaction isolation also applies |
| `flushCache = true` clears all app caches | Affects only MyBatis's cache mechanism within the relevant scope |
| `timeout = 5` caps the whole API at five seconds | It is a JDBC statement timeout, not an end-to-end request deadline |
| `useGeneratedKeys = true` makes insert return the ID | ID is assigned via `keyProperty`; regular DML still returns affected row count |
| Having an ID means data is committed | ID can be assigned before commit and remain on the object after rollback |
| `FORWARD_ONLY` sorts by primary key | Data ordering must be specified via `ORDER BY` |
| `@Options` enables batching | Session or integration `ExecutorType` determines batching |
| Adding one option leaves other defaults untouched | Annotation defaults can still participate in statement configuration |

## 15. Key Takeaways

`@Options` configures how a statement executes without changing the application's responsibility to write SQL and manage transactions. Read each option by the layer it affects: JDBC statement, ResultSet, generated keys, or MyBatis cache.

For routine methods, the `PREPARED` default and minimal configuration are usually sufficient. When specific needs arise around generated keys, large result streaming, execution limits, or caching, state intent explicitly and test against the actual driver and session management used by the application.