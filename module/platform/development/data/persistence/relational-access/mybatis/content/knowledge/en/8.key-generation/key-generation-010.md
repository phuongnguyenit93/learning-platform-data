# JDBC Driver Compatibility Limits for Key Generation

A MyBatis key-retrieval configuration working on a development machine is not enough to assert it will work identically across every DBMS or JDBC driver. The database is responsible for generating values, the driver decides how to supply those values via JDBC, and MyBatis assigns results onto Java parameters. If even one link behaves differently from expectations, the application can insert data successfully yet receive no key, incomplete keys, or the wrong value.

This lesson belongs to the **Key Generation** chapter of the **MYBATIS** module. The focus is on understanding compatibility boundaries when writing SQL explicitly, using Mappers and `SqlSession`, and choosing appropriate testing, transaction, and batching strategies. We do not build a blanket guarantee table claiming a driver name supports all cases; what must be verified is the exact combination your application deploys.

## 1. "Key Generation Support" Means Different Things

When saying a system supports generated keys, distinguish at least four capabilities:

1. The database can generate a column value, such as identity, auto-increment, sequence, or default.
2. The JDBC driver can return generated keys after a write statement.
3. The driver can return the right columns, right row count, and right data types the application needs.
4. MyBatis can assign those values onto the right properties of input objects.

These four capabilities do not automatically imply one another.

For example, a table having an identity column does not guarantee the driver returns all keys for a multi-statement batch. A driver returning a `ResultSet` also does not guarantee the first column is the primary key the Mapper expects.

A useful expression describing the scope to verify is:

```text
DBMS + server version
          + schema and key-generation mechanism
          + JDBC driver and version
          + connection properties
          + specific SQL statement
          + execution mode
          + MyBatis version and configuration
```

Compatibility belongs to this entire combination, not just the DBMS name.

## 2. Responsibility Boundaries Between Database, JDBC, and MyBatis

```text
Mapper receives object without ID
             |
             v
MyBatis prepares statement requesting generated keys
             |
             v
Driver sends command to the database
             |
             v
Database inserts row and generates value
             |
             v
Driver returns ResultSet of generated keys
             |
             v
MyBatis converts types and assigns to keyProperty
```

| Component | Responsible For | Does Not Automatically Guarantee |
| --- | --- | --- |
| Database | Generating values per schema and executing SQL | That the driver will return those values across all JDBC APIs |
| JDBC driver | Translating JDBC requests into server-appropriate operations | Equal support across all SQL forms, batching, and column lists |
| MyBatis | Choosing retrieval mechanism, reading results, assigning to parameters | Overcoming missing driver features or driver-specific quirks |
| Application | Designing assignment targets, transactions, and verifying results | That non-`null` ID alone means data committed accurately |

`useGeneratedKeys="true"` does not generate keys in Java. It requests using JDBC's generated-keys mechanism. If the driver does not return suitable keys, MyBatis cannot deduce the exact key of the newly inserted row on its own.

## 3. Two Forms of Generated-Keys Requests to Distinguish

With `PreparedStatement`, JDBC can be asked to return keys generically:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    Statement.RETURN_GENERATED_KEYS
);
```

Or by a list of column names:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    new String[] { "customer_id" }
);
```

After execution:

```java
ResultSet keys = statement.getGeneratedKeys();
```

For a MyBatis statement using JDBC key retrieval, `keyColumn` relates to requesting columns by name:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

Distinguish:

- `keyColumn="customer_id"`: column name on the database/driver side.
- `keyProperty="id"`: receiving property on the Java side.

A driver may support the generic request while having limitations with the column-name overload or specific statement types. Limitations may surface as exceptions, empty key sets, or unexpected results. Verify the exact overload and statement type MyBatis uses.

Examples in this lesson focus on `PreparedStatement`, which is MyBatis's standard default. Do not extrapolate this capability to all stored procedures or all other statement types.

## 4. Starting Point: Checking Driver-Declared Capabilities

JDBC metadata provides initial signals:

```java
DatabaseMetaData metadata = connection.getMetaData();

System.out.println(metadata.getDatabaseProductName());
System.out.println(metadata.getDatabaseProductVersion());
System.out.println(metadata.getDriverName());
System.out.println(metadata.getDriverVersion());
System.out.println(metadata.supportsGetGeneratedKeys());
System.out.println(metadata.supportsBatchUpdates());
```

This information helps answer:

- Which DBMS is the connection actually reaching?
- Which driver and version is actually loaded?
- Does the driver declare support for generated keys or batch updates?

However:

```text
supportsGetGeneratedKeys() = true
supportsBatchUpdates() = true
```

does not mean:

```text
Every batch returns all keys
Every multi-row INSERT preserves expected key order
Every trigger- or default-generated column is returned
Every key data type converts to Java cleanly
```

Metadata is a diagnostic input, not full certification for a business case. The decisive test remains executing your application's exact SQL with its exact connection configuration.

## 5. Limits on Returned Columns

### 5.1. Generated Keys Do Not Always Consist Solely of the Primary Key

The name "generated keys" easily misleads people into thinking the result definitely contains only one primary key column. In practice, the column set returned by a driver can vary by request mode and DBMS.

In some cases, the driver returns a single identity column. In other cases, it returns multiple columns of the inserted row or a row identifier differing from the key type the application expects.

Consider the table:

```sql
CREATE TABLE customer_record (
    email VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

If the driver returns columns in order `email`, `customer_id`, `display_name`, configuring only `keyProperty="id"` does not mean MyBatis will look up `customer_id` by name.

MyBatis's standard JDBC key retriever assigns result columns positionally into the target property list. Therefore, explicitly requesting the key column via `keyColumn` may be necessary.

### 5.2. `keyColumn` Also Depends on Driver Support

```xml
keyProperty="id"
keyColumn="customer_id"
```

The configuration above clarifies intent, yet you must verify the driver accepts column names in that form. Case rules, quoted identifiers, and support for requesting multiple columns can vary.

Do not place Java property names, `@Param` aliases, or SQL expressions inside `keyColumn`:

```text
customer_id        intended column name
customer.id        Java path, not a column name in this example
MAX(customer_id)   SQL expression, not a generated-keys column declaration
```

### 5.3. Key-Generation Mechanisms Requiring Attention

| Database Mechanism | What to Verify |
| --- | --- |
| Identity/auto-increment | Which columns are returned; whether `keyColumn` is needed |
| Sequence used inside `INSERT` | Whether the driver returns the value used as the key or a pre-fetch strategy is needed |
| Default values | Whether default columns appear in supported generated-keys results |
| Trigger setting or altering keys | Whether the driver-returned value reflects the target row's true key |
| Stored procedures | Whether the value to receive belongs to generated keys, an OUT parameter, or a separate result set |

Do not assume every server-computed value appears in `getGeneratedKeys()`.

## 6. Limits on Row Count and Key Order

A single `INSERT` and a multi-row `INSERT` are two distinct test cases.

Multi-row example:

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES
    <foreach collection="customers" item="customer" separator=",">
        (#{customer.email}, #{customer.displayName})
    </foreach>
</insert>
```

Assume the Mapper has:

```java
int insertMany(@Param("customers") List<Customer> customers);
```

To receive keys accurately, all conditions must hold:

1. Multi-row SQL is accepted by the DBMS.
2. The driver returns keys for the inserted rows.
3. The key count suffices for all elements requiring updates.
4. The order of key rows matches assignment onto the input list.
5. The key target is declared accurately and is writable.

Having two non-`null` keys does not prove they were assigned to the right people. Use each ID to read back the record and compare a distinguishing field such as email.

Do not fill in missing keys with arithmetic:

```text
Second row ID = First row ID + 1
```

Sequences can have gaps, auto-increment can use different step increments, triggers can intervene, and concurrent transactions can interleave values. No `keyProperty` or `keyColumn` setting turns this arithmetic into a valid guarantee.

## 7. Batching Is a Separate Compatibility Tier

`ExecutorType.BATCH` places multiple statement calls into a JDBC batch. It differs from a single SQL statement with multiple `VALUES` tuples.

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        for (Customer customer : customers) {
            mapper.insert(customer);
        }

        session.flushStatements();

        for (Customer customer : customers) {
            if (customer.getId() == null) {
                throw new IllegalStateException("Missing keys after batch");
            }
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

The example assumes the `insert` statement configures generated keys, each element is a distinct `Customer`, and the Mapper is registered.

Limits to understand:

- Before the batch executes, IDs may not be assigned yet.
- `flushStatements()` executes pending statements, yet does not mean commit.
- A driver supporting batch updates does not guarantee full support for batch generated keys.
- Driver batch-optimization or rewrite options can alter the execution path compared to single statements.
- Errors may only surface at flush time rather than on individual Mapper calls.

Provisional return values from write calls in batch mode must not be read as actual row counts for those commands. When reading JDBC batch results, understand statuses such as `Statement.SUCCESS_NO_INFO`; they describe update counts, not generated keys.

Each row should have its own parameter object. Reusing one object and mutating it repeatedly can break the clear association between pending commands and key targets.

## 8. Specialized Syntax Changes Result Semantics

### 8.1. Upserts and Conflict Skipping

A statement might:

- Insert a new row.
- Update an existing row.
- Skip a row due to conflict.

These three branches do not share identical key-generation semantics. An object still carrying a stale ID from an earlier call can also mislead an `id != null` check.

Do not carry single-`INSERT` expectations straight into upserts. Define the expected ID behavior in every branch and test the insert branch, update branch, and no-op branch alike.

### 8.2. `RETURNING` or `OUTPUT`

Some DBMSs have syntax to return data directly from write statements, such as:

```sql
INSERT INTO customer_record (email, display_name)
VALUES (?, ?)
RETURNING customer_id;
```

This example uses PostgreSQL syntax. SQL Server has an `OUTPUT` mechanism with its own syntax.

A result set returned directly by SQL and generated keys retrieved via JDBC are two mapping paths that must be distinguished. Depending on the DBMS and driver, they may relate at the implementation layer, yet applications should not treat the two MyBatis configuration styles as identical.

If choosing to map data returned directly from a write statement, use statement configuration suited to your MyBatis version, including flagging the statement as modifying data and handling cache appropriately. Do not just append `RETURNING` to an `<insert>` and expect the Mapper's return value to turn into the ID.

### 8.3. Triggers and Internal Side Effects

Triggers can create auxiliary data, assign keys, or alter values. Verify that the key returned by the driver actually belongs to the row the application expects, especially when the schema runs multi-step server-side writes.

A test against a triggerless table does not adequately represent a table with triggers in deployment.

## 9. Different DBMSs Raise Different Questions

The table below points out areas to verify rather than serving as an absolute compatibility matrix across all driver versions.

| DBMS | Points Commonly Requiring Verification |
| --- | --- |
| MySQL/MariaDB | Auto-increment keys, multi-row inserts, driver-optimized batches, upsert or conflict-skip branches |
| PostgreSQL | Generated-keys column set, key column not first in table, need to specify `keyColumn`, option to use `RETURNING` |
| SQL Server | Identity, behavior with triggers, choice between generated keys and `OUTPUT`-returned data |
| Oracle Database | Identity or sequence mechanisms, driver's return-column requirements, distinguishing business keys from row identifiers if the driver returns a different value kind |
| In-memory test databases | Differences from real servers in syntax and generated keys, even when compatibility mode is enabled |

Even when two DBMSs share the same "auto-incrementing key" concept, driver APIs and returned data can differ. Avoid building an abstraction layer solely around that generic label and skipping tests on the target DBMS.

## 10. Limits on Key Data Types

Picking the right column is not enough; the data type must fit as well.

| Type or Scenario | Risk to Consider |
| --- | --- |
| Standard `BIGINT` | Using `Integer` in Java risks overflow as data grows |
| Unsigned integers exceeding `Long` range | `Long` may not cover the column's full value range |
| High-precision numeric keys | Driver may supply a numeric type requiring exact mapping |
| UUID or DBMS-specific types | Must verify actual JDBC type and conversion to the Java type |
| Specialized row identifiers | Must not assume they are the application's numeric keys |

A `TypeHandler` can help convert from JDBC types to Java types when needed. It cannot fix cases where the driver returns the wrong column, omits key rows, or returns only partial keys in a batch.

For the key-receiving object, prefer reference types like `Long` to distinguish unassigned state from primitive defaults. The target must be updatable, such as via an appropriate setter.

## 11. A JDBC Probe to Separate Driver Issues from Mapper Issues

When unsure whether a bug lies in the driver or the `keyProperty` path, use a small integration test calling JDBC directly with the same DataSource.

The example below assumes `customer_record` has a database-generated `customer_id`:

```java
String sql = """
    INSERT INTO customer_record (email, display_name)
    VALUES (?, ?)
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement statement = connection.prepareStatement(
                sql, new String[] { "customer_id" })) {
            statement.setString(1, "driver-probe@example.com");
            statement.setString(2, "Driver Probe");

            int rows = statement.executeUpdate();
            if (rows != 1) {
                throw new IllegalStateException("Did not insert exactly one row");
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                ResultSetMetaData resultMetadata = keys.getMetaData();

                for (int column = 1;
                        column <= resultMetadata.getColumnCount();
                        column++) {
                    System.out.println(
                        resultMetadata.getColumnLabel(column)
                        + " / "
                        + resultMetadata.getColumnTypeName(column)
                    );
                }

                if (!keys.next()) {
                    throw new IllegalStateException("No key row returned");
                }

                Object key = keys.getObject(1);
                if (key == null) {
                    throw new IllegalStateException("Key is NULL");
                }

                System.out.println(key.getClass().getName());
                System.out.println(key);
            }
        }
    } finally {
        connection.rollback();
    }
}
```

The example requires classes from `java.sql` and a configured DataSource. Its purpose is observing the shape of data returned by the driver in the test environment.

You can write a separate probe using `Statement.RETURN_GENERATED_KEYS` and compare column counts, column names, and data types against the explicit `customer_id` form. Each probe must manage its own transaction and test data appropriately.

The results narrow down the fault:

```text
Direct JDBC does not return the right key
    -> check SQL, schema, database, driver, and connection properties

Direct JDBC returns the right key, yet MyBatis fails to assign it
    -> check keyProperty, @Param, keyColumn, property type, and statement config
```

Do not put both manual JDBC probes and Mapper calls in the same customer-creation flow. This is a diagnostic tool, not a secondary key-retrieval mechanism in business code.

## 12. Transactions Are Not Synonymous with Receiving a Key

An `INSERT` statement may return an ID before commit. This lets you use the ID to create child records within the same transaction, yet does not prove the overall business operation succeeded.

```text
INSERT succeeds
    -> driver returns key
    -> MyBatis assigns ID
    -> subsequent command fails
    -> rollback
```

After rollback:

- The row may never have become committed data.
- The ID on the Java object may still remain intact.
- The key generator may have consumed a value, creating a gap in the series.

In Spring Boot, Mappers must participate in the right DataSource and transaction manager. If you manually open another connection to query "the last key," you may have left the connection context that produced the key.

Session-scoped "last value" functions or queries, if used in a specific strategy, must adhere strictly to the scope defined by the DBMS. Do not invoke them through an independent session and treat the result as the key of a prior Mapper command.

Do not use `SELECT MAX(id)` to locate the newly created key. Transaction isolation levels do not turn this approach into a suitable key-retrieval protocol under concurrent inserts.

## 13. When Generated Keys Do Not Meet Requirements

### 13.1. Fetching a Sequence Beforehand with `selectKey`

If the design proactively fetches a sequence number beforehand to pass into `INSERT`, `selectKey` can be chosen.

PostgreSQL example with a table design using numeric keys supplied by the application after fetching a sequence:

```sql
CREATE SEQUENCE customer_id_seq;

CREATE TABLE customer_record (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL
);
```

```xml
<insert id="insertWithSequence">
    <selectKey keyProperty="id"
               resultType="long"
               order="BEFORE">
        SELECT nextval('customer_id_seq')
    </selectKey>

    INSERT INTO customer_record (customer_id, email, display_name)
    VALUES (#{id}, #{email}, #{displayName})
</insert>
```

The example assumes a POJO without `@Param` wrapping at the root. If the parameter is named, update the path accordingly.

This is a different strategy from generated keys, using a different schema than the identity example above. Do not add it to a statement using an identity column where the server forbids passing IDs, nor use it as an implicit fallback alongside `useGeneratedKeys`.

Pre-fetching sequences can still leave gaps if subsequent operations fail.

### 13.2. Using the DBMS's Data-Returning Syntax

If needing multiple server-generated values, syntax like `RETURNING` or `OUTPUT` may fit. Configure MyBatis to map the result set accurately and manage write side effects according to your MyBatis version's capabilities.

### 13.3. Generating IDs in the Application

With a design choosing application-assigned keys such as UUIDs, the application knows the key before writing and can pass it directly in SQL. This choice must suit column types, unique constraints, index sizing, and business needs.

Do not overhaul the entire key model just to mask a `keyProperty` configuration mistake. Identify where the actual limitation lies first.

## 14. Designing Meaningful Compatibility Tests

Mocking a Mapper cannot test the driver's generated keys. A test running solely on an in-memory database can also miss behaviors of the deployment environment.

The test suite should cover features the application uses:

| Test Case | What to Verify |
| --- | --- |
| Single `INSERT` | ID present, right type, reads back the exact record |
| Key column not first in table | `keyColumn` selects the right column in target environment |
| `@Param`-annotated parameter | Assigns to the right object, such as `customer.id` |
| Single multi-row `INSERT` | Complete keys and accurate mapping between IDs and row payloads |
| Batching | Keys available after batch execution, complete for all objects |
| Upsert or conflict skipping | Each branch yields results per business contract |
| Real triggers/defaults | Received values reflect the intended keys |
| Rollback | Data does not commit even though objects may retain IDs |
| Concurrent inserts | Each request receives its own key |

A minimal JUnit verification snippet:

```java
Customer customer = new Customer(
    "compatibility-test@example.com",
    "Compatibility Test"
);

assertNull(customer.getId());

int rows = mapper.insert(customer);

assertEquals(1, rows);
assertNotNull(customer.getId());

Customer loaded = mapper.findById(customer.getId());
assertNotNull(loaded);
assertEquals(customer.getEmail(), loaded.getEmail());
```

This snippet assumes a POJO with `id`, `email`, `displayName`, a real Mapper, and database fixtures. With batching, check timing and how row counts are read must be adjusted for batch mechanics.

What matters is verifying the link between the ID and newly written data. Do not merely assert the ID is positive, non-`null`, or different from the prior ID.

### When to Re-Run?

The following changes can invalidate prior assumptions:

- Changing or upgrading the JDBC driver.
- Upgrading the DBMS or MyBatis.
- Enabling driver batch-optimization options.
- Switching from single inserts to multi-row inserts or batching.
- Adding triggers, changing key columns, or changing key-generation methods.
- Switching to a different DataSource or connection path.

Record actual versions and relevant connection properties in test outputs while avoiding logging credentials.

## 15. Process for Choosing a Key-Retrieval Mechanism

You can follow this sequence for a new requirement:

1. Determine whether keys are generated by the application or the database.
2. If database-generated, start with a single statement and one object with a clear assignment target.
3. Declare `useGeneratedKeys`, `keyProperty`, and `keyColumn` appropriately.
4. Verify on the target DBMS, driver, and schema.
5. Expand to multi-row inserts or batching only after dedicated test cases exist.
6. If the driver falls short, choose an alternative strategy with an explicit contract.
7. Retain those tests during upgrades or performance tuning.

This selection process prevents treating a speedup option as purely a performance change. If a batch optimization alters key-return behavior, it also alters application correctness.

## 16. Practice Exercise

Using your project's DBMS and JDBC driver:

1. Record the driver and server names and versions via JDBC metadata.
2. Create a table with a generated key column and a unique distinguishing field such as email.
3. Write a single-insert MyBatis statement and retrieve the key into a POJO.
4. Query back using that key and verify the matching email.
5. If the driver supports it, compare generic generated-keys requests against column-name requests.
6. Test multi-row inserts and batching in independent cases; verify complete keys and per-row data accuracy.
7. Roll back an operation that already received an ID and observe the remaining state on the Java object.
8. Document which statement forms were verified and which remain unused.

You complete the exercise when you can explain why `supportsGetGeneratedKeys()` does not replace integration tests, why a driver supporting batch updates does not necessarily return complete batch generated keys, and when to consider an alternative mechanism.

## 17. Key Takeaways

- Key-retrieval capability belongs to the specific combination of database, schema, driver, SQL, and execution mode.
- `useGeneratedKeys` asks JDBC to return keys; MyBatis cannot deduce missing keys on its own.
- Verify columns, data types, row counts, and order of generated keys.
- `keyColumn` helps specify columns yet still depends on driver support.
- Single inserts, multi-row inserts, batching, upserts, and trigger-backed writes must be tested separately.
- A key assigned onto an object does not prove the transaction committed.
- When generated keys do not fit, pick another strategy intentionally and continue testing against the target DBMS.