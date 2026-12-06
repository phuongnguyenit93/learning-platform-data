# Registering and Retrieving Mappers with SqlSession.getMapper

## 1. From a Java Interface to an SQL Operation

In the **MYBATIS** module, a Java application actively writes SQL and uses MyBatis to map parameters and results back to objects consistently. A Mapper interface provides a convenient call site for the application, but an interface itself contains no SQL execution code. MyBatis needs to know the interface, its corresponding statements, and the session that will execute the call.

This lesson belongs to the **Mapper** chapter and focuses on two steps:

1. **Registering the Mapper** in the Configuration used to build SqlSessionFactory.
2. **Retrieving the Mapper** from a SqlSession via `getMapper(...)` and using it within that session's scope.

After this lesson, you should be able to distinguish three states: the interface is on the classpath, the interface is in the Mapper registry, and the method has a corresponding SQL statement. These are three separate things, and missing any one can prevent the feature from working.

This foundation continues to apply when Mappers use XML, dynamic SQL, resultMap, or TypeHandler. For transactions, caching, batching, and Spring Boot integration, session management needs additional consideration, yet the Mapper contract must remain clear.

## 2. Registering and Retrieving a Mapper Happen at Two Distinct Times

```mermaid
flowchart TD
    A[Initialize Configuration] --> B[Register interfaces and statements]
    B --> C[Build SqlSessionFactory]
    C --> D[Open SqlSession for work]
    D --> E[getMapper with interface Class]
    E --> F[Mapper proxy bound to session]
    F --> G[Invoke method]
    G --> H[Execute statement through session]
```

Registration typically happens at application startup. Retrieving and directly using a Mapper occurs within the scope of a unit of work.

```text
Configuration knows AccountMapper
    ≠
One Mapper usable across every session and every thread
```

The registry supplies the metadata to create the Mapper. A proxy obtained from a specific session uses that exact session to perform operations.

Do not rebuild the factory or re-add Mappers to Configuration before every query. Once the factory is shared, keep configuration stable to avoid behavior changing across threads.

## 3. Three Conditions to Verify Separately

| Condition | Question | Example Error If Missing |
| --- | --- | --- |
| Class/interface on classpath | Can the JVM load `AccountMapper.class`? | Class loading error or wrong runtime module |
| Mapper registered | Does the right Configuration's registry know this interface? | Cannot retrieve Mapper via `getMapper` |
| Corresponding statement exists | Does the target method have appropriate SQL? | `Invalid bound statement` when calling method |

An empty interface or an interface with a method lacking declared SQL can still be registered under the core mechanism. Successfully obtaining a proxy is not proof that all its methods have SQL and will execute successfully.

Conversely, MyBatis provides APIs for executing directly by statement name. A statement's existence does not automatically prove an arbitrary Mapper interface is registered.

## 4. Mapper Registry and getMapper

Inside Configuration, MyBatis manages the set of registered Mappers. When calling:

```java
AccountMapper mapper = session.getMapper(AccountMapper.class);
```

conceptually, MyBatis:

1. Looks up the `AccountMapper` interface in the registry of the Configuration the session uses.
2. Creates a suitable proxy for that interface.
3. Associates the proxy's execution mechanism with the current SqlSession.
4. Returns an object of Java type `AccountMapper` to the caller.

The API is generic:

```java
<T> T getMapper(Class<T> type);
```

Callers do not need to cast from `Object`, write `AccountMapperImpl`, or manually construct proxies.

`getMapper(...)` does not mean "read all table data." It retrieves an object representing the Mapper API. Business SQL runs when the corresponding method is invoked, aside from differences caused by caching or operation type.

Do not rely on proxy class names or compare identity between two proxies to verify whether a Mapper is registered properly. What matters is checking the interface, Configuration, session, and execution results.

## 5. Main Example: Registering via Java and SQL Annotations

This example uses PostgreSQL and core MyBatis to separate registration clearly from Spring scanning mechanisms.

### 5.1. Preparing Test Data

In a dedicated test database:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

INSERT INTO accounts (id, display_name)
VALUES (1001, 'Nguyễn An');
```

This script initializes a table that does not yet exist. If the environment already has the table, inspect its state before acting. Sample data must be committed so the application connection can see it under the active transaction isolation mode.

### 5.2. Declaring the Mapper

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface AccountMapper {
    @Select("SELECT display_name FROM accounts WHERE id = #{id}")
    String findDisplayName(@Param("id") long id);

    @Update("UPDATE accounts SET display_name = #{name} WHERE id = #{id}")
    int rename(@Param("id") long id, @Param("name") String name);
}
```

In this example:

- The interface defines the API used by callers.
- Annotations define SQL for the statements.
- `@Param` provides explicit parameter names for use in `#{...}`.
- SQL uses bound values rather than concatenating inputs directly into SQL syntax.

No step automatically registers the interface merely because the file compiled.

### 5.3. Initialization and Query Program

The project requires MyBatis core and the PostgreSQL JDBC driver on the runtime classpath. The following program reads connection settings from environment variables and registers the Mapper in Java:

```java
package example.mybatis;

import javax.sql.DataSource;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MapperDemo {
    private MapperDemo() {
    }

    public static void main(String[] args) {
        long id = args.length == 0 ? 1001L : Long.parseLong(args[0]);
        if (id <= 0) {
            throw new IllegalArgumentException("Account ID must be positive");
        }

        DataSource dataSource = new UnpooledDataSource(
                "org.postgresql.Driver",
                requiredEnvironment("DB_URL"),
                requiredEnvironment("DB_USERNAME"),
                requiredEnvironment("DB_PASSWORD"));

        SqlSessionFactory factory = createFactory(dataSource);
        if (!factory.getConfiguration().hasMapper(AccountMapper.class)) {
            throw new IllegalStateException("AccountMapper is not registered");
        }
        if (!factory.getConfiguration().hasStatement(
                "example.mybatis.AccountMapper.findDisplayName")) {
            throw new IllegalStateException("Query statement is not registered");
        }

        try (SqlSession session = factory.openSession()) {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            String name = mapper.findDisplayName(id);
            if (name == null) {
                System.out.println("Account not found: " + id);
            } else {
                System.out.println("Display name: " + name);
            }
        }
    }

    private static SqlSessionFactory createFactory(DataSource dataSource) {
        Environment environment = new Environment(
                "learning", new JdbcTransactionFactory(), dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.addMapper(AccountMapper.class);
        return new SqlSessionFactoryBuilder().build(configuration);
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

Supply `DB_URL` as the PostgreSQL JDBC URL of the test database, along with username and password via runtime environment variables. Never put real passwords into code repositories or logs. The helper in the example requires non-empty values; if your environment uses special authentication mechanisms, adjust the connection contract accordingly.

`UnpooledDataSource` keeps the small program free of pool lifecycle configuration. Production services should choose and configure a DataSource suited to their environment.

### 5.4. The Most Important Registration Line

```java
configuration.addMapper(AccountMapper.class);
```

This line puts the Mapper interface into the configuration. When processing the interface, MyBatis reads the SQL annotations and builds statement metadata.

If this line is omitted in a plain Java program, having the interface and annotations on the classpath is still not enough for `session.getMapper(AccountMapper.class)` to work.

### 5.5. Comparing Results

With initial data and ID `1001`:

```text
Display name: Nguyễn An
```

With an ID guaranteed not to exist, such as `9999` in the test dataset:

```text
Account not found: 9999
```

The `display_name` column is declared `NOT NULL`, so in this example a `null` name result represents no matching row. If querying a nullable column, a scalar `null` cannot distinguish "no row" from "row exists with NULL column"; when that distinction matters, design an appropriate result type.

## 6. XML Registration: Interface and Statements Must Match

Another approach is moving SQL into Mapper XML. When using this approach for the same interface, remove the corresponding SQL annotations to avoid duplicate statement definitions.

### 6.1. Interface Using XML

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    String findDisplayName(@Param("id") long id);
    int rename(@Param("id") long id, @Param("name") String name);
}
```

### 6.2. Mapper XML Content

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.AccountMapper">
    <select id="findDisplayName" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
    </select>

    <update id="rename">
        UPDATE accounts
        SET display_name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Namespace and statement id combine into full names:

```text
example.mybatis.AccountMapper.findDisplayName
example.mybatis.AccountMapper.rename
```

With standard Mapper interfaces, the namespace must match the interface's fully qualified name and `id` must match the method name. MyBatis does not distinguish overloads in XML solely by parameter type; use distinct operation names when semantics or contracts differ.

### 6.3. Two XML Loading Approaches to Distinguish

| Registration Method | XML Location to Understand |
| --- | --- |
| Explicit resource loading | Uses the declared resource path, e.g., `mapper/AccountMapper.xml` |
| Registering interface with XML auto-lookup | Uses the convention path matching interface name, e.g., `example/mybatis/AccountMapper.xml` |

Registering a resource in XML configuration:

```xml
<mappers>
    <mapper resource="mapper/AccountMapper.xml"/>
</mappers>
```

Place this inside a complete MyBatis configuration with an appropriate Environment. When the XML loads and its namespace points to an interface on the classpath, the Mapper XML loader links the corresponding interface with the registry as needed.

Registering by class:

```xml
<mappers>
    <mapper class="example.mybatis.AccountMapper"/>
</mappers>
```

Or keeping the Java approach:

```java
configuration.addMapper(AccountMapper.class);
```

When relying on XML auto-lookup by interface, the resource must sit at `example/mybatis/AccountMapper.xml` on the classpath. In standard source layout:

```text
src/main/resources/example/mybatis/AccountMapper.xml
```

Putting the XML at `mapper/AccountMapper.xml` and calling `addMapper(...)` will not make MyBatis scan every directory. This is a common reason a registry knows an interface yet lacks its statements.

Do not combine multiple registration approaches simultaneously without tracking which resources are already loaded. MyBatis tracks processed resources to avoid certain duplicate reads, yet explicitly declaring duplicate SQL or re-registering the same interface improperly can still fail startup.

## 7. Package Scanning and Limitations of the @Mapper Annotation

You can register a group of Mappers in Java:

```java
configuration.addMappers("example.mybatis.mapper");
```

Or in XML:

```xml
<mappers>
    <package name="example.mybatis.mapper"/>
</mappers>
```

Organizing Mappers into a dedicated package keeps scan scope manageable. SQL must still come from annotations, XML via the appropriate discovery mechanism, or corresponding statement registration steps.

Package scanning in MyBatis core does not mean every XML in an arbitrary directory is automatically loaded. Nor should it be assumed identical to Spring's Mapper scanner.

Placing `@Mapper` on an interface in a plain Java `main` program does not activate scanning. In plain Java, registration via API or XML configuration is still required. In MyBatis-Spring/Spring Boot, the annotation and `@MapperScan` may be used by the integration layer to create injectable Mapper beans.

## 8. Scope of Life: A Direct Mapper Is Bound to Its SqlSession

### 8.1. Proper Usage Pattern

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    String name = mapper.findDisplayName(1001L);
    // Use the read result within the scope of work.
}
```

The factory can be reused across the application's lifetime. Sessions typically live for a single unit of work, and directly retrieved Mappers must not outlive that session.

### 8.2. Out-of-Scope Pattern

```java
public AccountMapper mapperForLater(SqlSessionFactory factory) {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(AccountMapper.class);
    }
}
```

This method returns a proxy bound to an already-closed session. The caller receives a Java object that no longer has a valid session context to execute SQL through.

The fix is to perform data operations inside the session-managed block and return the result, or design a clear session/transaction management layer. Do not keep sessions open indefinitely just so proxies stay alive.

### 8.3. Do Not Share Direct Mappers Across Threads

A standard SqlSession cannot be shared across multiple threads. A Mapper obtained directly from it uses that exact session, so sharing the proxy does not avoid concurrency issues.

```text
Share the factory
    → open an appropriate session per unit of work
        → obtain Mapper inside the session
            → execute and finish the work
```

Do not pass a direct Mapper into an asynchronous task and close the session on the original thread. The new task needs its own appropriate session/transaction scope.

### 8.4. When Results Still Depend on Resources

A scalar value already read can usually be used after the session closes. With a Cursor or lazy loading strategies, results may still depend on active resources or data access context.

Do not conclude that returning an object or a Cursor always means all required data has already been completely read.

## 9. Transactions When Calling Write Mappers

Retrieving a Mapper does not automatically start a suitable business transaction boundary. In plain Java, you must set the auto-commit mode and perform commit/rollback.

Example using the `rename` method:

```java
public static void renameAccount(
        SqlSessionFactory factory, long id, String name) {
    if (name == null || name.trim().isEmpty()) {
        throw new IllegalArgumentException("Display name cannot be empty");
    }
    try (SqlSession session = factory.openSession(false)) {
        try {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            int affectedRows = mapper.rename(id, name);
            if (affectedRows == 0) {
                throw new IllegalStateException("No rows were updated");
            }
            session.commit();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

This example assumes a normal update path such as SIMPLE, not BATCH. Affected row counts reported by JDBC can also vary across databases/drivers, especially when the new value equals the old value; verify your environment's contract before drawing fine-grained business inferences.

`openSession(false)` requests a session without auto-commit. Do not assume closing a session automatically commits changes.

### Multiple Mappers in the Same Unit of Work

Multiple registered Mappers can be obtained from the same session:

```text
One SqlSession
    → AccountMapper performs an update
    → Another Mapper performs a related operation
    → commit when all succeed
```

Sharing a session routes operations through that execution/transaction context per configuration. If each helper opens a separate session and commits independently, sharing a factory does not merge them into an atomic transaction.

With the BATCH executor, execution timing and immediate return values from updates differ from the standard path. That is why keeping session type clear is important when interpreting Mapper call results.

## 10. How Does getMapper Differ from selectOne by Statement Name?

Both approaches can execute the same registered query:

```java
String name = session.getMapper(AccountMapper.class)
        .findDisplayName(1001L);
```

With the corresponding XML statement, calling by name looks like:

```java
java.util.Map<String, Object> parameters =
        new java.util.HashMap<String, Object>();
parameters.put("id", 1001L);
String name = session.selectOne(
        "example.mybatis.AccountMapper.findDisplayName", parameters);
```

| Aspect | Mapper Interface | Calling by Statement ID String |
| --- | --- | --- |
| Java call site | Named, typed method | Statement name string with parameter object |
| Compile-time checking | Checks method signature | Cannot catch typos in the ID string |
| Requires registered interface | Yes | Not mandatory for the ID-based API itself |
| Requires valid statement | Yes, for invoked SQL methods | Yes |
| Resource lifecycle | Tied to SqlSession | Tied to SqlSession |

Mappers let callers express data access contracts in Java and support refactoring better at call sites. However, compiling an interface still does not prove the namespace, statement ID, or mappings are correct; integration testing remains necessary.

Do not switch to string calls merely to work around an unexplained registration error. First inspect the registry and statements of the factory in use.

## 11. Inspecting the Registry in the Right Place

Two helpful checks:

```java
Configuration configuration = factory.getConfiguration();
boolean knownMapper = configuration.hasMapper(AccountMapper.class);
boolean knownStatement = configuration.hasStatement(
        "example.mybatis.AccountMapper.findDisplayName");
```

Interpretation:

| Mapper | Statement | What to Consider |
| --- | --- | --- |
| No | No | Configuration not loaded properly or resource not registered |
| Yes | No | Interface registered, but corresponding SQL is missing or unloaded |
| Yes | Yes | Necessary metadata present; check execution, parameters, and data next |
| No | Yes | Statement exists, but the queried interface is not in the corresponding registry |

You must inspect the exact factory that the session actually uses. An application may have multiple factories for multiple data sources; checking factory A does not prove factory B has the Mapper.

In multi-classloader environments, two classes with the same display name loaded by different classloaders may not be the same Java type. When class sources or modules behave unexpectedly, inspect both classloaders and the runtime classpath.

Do not mutate the registry dynamically during an active request just to make `hasMapper` return `true`. Fix the bootstrap process and reinitialize under a managed lifecycle.

## 12. Distinguishing from Spring-Injected Mappers

A Mapper obtained directly from SqlSession in this lesson has a session-bound lifecycle. A Mapper registered by MyBatis-Spring for injection typically routes through a mechanism such as SqlSessionTemplate, coordinating sessions with the active transaction context.

```text
Plain Java:
    caller opens session → getMapper → invoke → close session

MyBatis-Spring:
    service calls injected Mapper
        → integration mechanism selects/manages appropriate session
```

Therefore, a shared service can safely hold a properly injected Spring Mapper without implying it is holding a single shared direct SqlSession across threads.

Do not manually create a proxy from a hand-opened session and register it into Spring as a bean replacing the integration mechanism. Likewise, do not manually call commit/rollback or close sessions managed by the integration following the plain Java pattern.

When Spring has multiple factories, Mapper scanning must bind to the right factory or template. Transaction managers must also match the corresponding business data source.

## 13. Diagnosing Common Errors

| Symptom | Cause to Check |
| --- | --- |
| Mapper type is not known | Interface missing from the session Configuration's registry |
| `Invalid bound statement` | Missing SQL, wrong namespace/id, or XML not loaded |
| Duplicate Mapper registration error | Same interface added redundantly during bootstrap |
| Statement already exists error | Duplicate SQL definitions, e.g., same method in annotations and XML |
| `Parameter not found` | `@Param` name does not match `#{...}` expression |
| Proxy obtained, first query fails connection | Valid registry does not prove driver, URL, and database are ready |
| Using Mapper after session closed | Direct proxy outlived its SqlSession |
| Error appears only under concurrency | Sharing a direct session/Mapper or improper shared state |
| Group of Mappers hits wrong database | Registered into or retrieved from the wrong factory |

### Recommended Investigation Order

1. Identify which factory opened the session.
2. Check whether the interface exists in that registry.
3. Check the full name of the statement being called.
4. Determine whether SQL comes from annotations or XML and verify the resource is loaded.
5. Verify parameter names and result types.
6. Once configuration is valid, check database connectivity and real data.
7. Inspect session lifetime and exception handling paths.

Preserve the full root cause chain in logs while diagnosing. Do not change method name, namespace, and registration strategy simultaneously, or you will not know which change resolved the issue.

## 14. Meaningful Testing

A test that only mocks `AccountMapper` can verify service logic, but it does not prove the Mapper registry, XML, or SQL are correct.

Integration checks to include in a practice project:

| Scenario | Outcome to Confirm |
| --- | --- |
| Configuration initialization | Expected Mapper and statements are present |
| Find existing ID | Correct display name from test data |
| Find missing ID | Caller handles absence according to contract |
| Write data then commit | A new session reads the saved value |
| Write data then roll back | A new session sees the state prior to the change |
| Class-based XML configuration | Convention resource is found and statements exist |
| Run two independent jobs | Direct SqlSession is not shared between them |

Use isolated test data and known state. When verifying reads after commit/rollback, opening a new session avoids confusion caused by the old session's state or local cache.

Obtaining a proxy without calling a method tests only part of the path. Run at least one real query and assert concrete values.

## 15. Practice Exercises

### Exercise 1: Separate the Three Conditions

In a test project, keep the interface on the classpath but omit registration. Observe the error from `getMapper`. Restore registration, then try a method without SQL to distinguish a registry error from a statement error.

Make one change at a time and revert after observing. Never experiment on configurations serving production environments.

### Exercise 2: Move Annotations to XML

Move both SQL statements of `AccountMapper` into XML. Choose either explicit resource loading or convention-based XML lookup by interface. Verify the registry, statements, and returned data.

Do not keep SQL annotations for the same statements once moved to XML.

### Exercise 3: Check Session Scope

Write a function that opens a session, retrieves the Mapper, runs a query, and returns a scalar result. Compare it with a function that returns the Mapper after closing the session. Explain why the two return values have different resource requirements.

### Exercise 4: Transactions via Mapper

Rename an account in a test transaction, explicitly roll back, and read again in a fresh session. Then commit on test data and verify the updated value persists.

The goal is to see that `getMapper` provides the execution API, while change consistency depends on how sessions and transactions are structured.

## 16. Self-Check Questions

1. Why is having the interface on the classpath not enough to call `getMapper`?
2. Does successfully obtaining a Mapper proxy prove every method has SQL?
3. How do namespace and statement id bind to the interface and method?
4. When registering by class, at what path does MyBatis automatically look for XML?
5. Why should a Mapper obtained directly from a session not be kept after the session closes?
6. How does sharing a factory differ from sharing a SqlSession?
7. Why is sharing a factory insufficient for two operations in two different sessions to share a transaction?
8. When can calling `selectOne` by string work without a Mapper interface in the registry?
9. How does a Spring-injected Mapper differ in session management from the direct Mapper in this lesson?
10. What kind of test proves both registration and SQL execution rather than merely proxy creation?

The key contract to remember is: register interfaces and statements at startup, obtain the Mapper from the right session, call methods within a valid resource scope, and verify data results. From there, Mappers can expand to object mapping, dynamic SQL, TypeHandlers, and multi-step operations without losing track of the session or transaction serving the call.