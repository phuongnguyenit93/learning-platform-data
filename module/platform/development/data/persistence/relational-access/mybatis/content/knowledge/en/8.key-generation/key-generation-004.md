# The Role of `keyColumn` When Drivers and DBMSs Require It

When MyBatis retrieves a database-generated key, there are two separate questions: **which column to fetch from JDBC** and **which Java property to assign that value to**. `keyColumn` solves the first question; `keyProperty` solves the second.

This lesson belongs to the **Key Generation** chapter of the **MYBATIS** module. In MyBatis's SQL-explicit development style, key retrieval must be declared as accurately as parameter mapping and `resultMap`. We will focus on the role of `keyColumn`, differences across JDBC drivers and DBMSs, how to configure Mappers, and how to verify behavior on a real database.

## 1. Why Is `keyColumn` Still Needed When `keyProperty` Exists?

Suppose the application has an object:

```java
public class Customer {
    private Long id;
    private String email;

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
}
```

The Mapper has the configuration:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id">
    INSERT INTO customer (email)
    VALUES (#{email})
</insert>
```

`keyProperty="id"` states that MyBatis should write the key into `customer.id`. However, that setting does not automatically guarantee that the first column returned by the driver through generated keys is the table's `id` column.

If the driver returns a single column containing the exact key, the configuration above may work fine. If the driver returns multiple columns or needs the target column name specified explicitly, `keyProperty` alone may not be enough.

Explicitly configure both source and target:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer (email)
    VALUES (#{email})
</insert>
```

Do not interpret this as "MyBatis uses `resultMap` to look up a column named `id`." With the generated-keys mechanism, `keyColumn` participates in requesting the key column at the JDBC layer; assigning the returned values also depends on column order in the generated-keys result.

## 2. Three Concepts to Keep Separate

| Configuration | Which Side Does It Belong To? | Role |
| --- | --- | --- |
| `useGeneratedKeys="true"` | MyBatis/JDBC execution mechanism | Requests retrieving generated values after a write via generated keys |
| `keyColumn="customer_id"` | Database and JDBC | Specifies the column name the driver should return |
| `keyProperty="id"` | Java object | Specifies the property receiving the value |

A data-flow way to remember it:

```text
Column customer_id in the database
                  |
                  | keyColumn="customer_id"
                  v
ResultSet returned by JDBC getGeneratedKeys()
                  |
                  | assigns value to keyProperty="id"
                  v
Customer.id property in Java
```

Column names and property names do not need to be identical. For example:

```text
customer_id  ->  id
order_id     ->  orderId
payment_no   ->  paymentNumber
```

If they differ, keep the difference explicit in configuration. Do not rename columns to Java names merely because the project enables underscore-to-camel-case conversion.

## 3. How Does `keyColumn` Affect JDBC?

For statements using `PreparedStatement`, consider two ways of preparing the statement. This is JDBC code illustrating the mechanism, not code to add manually to a Mapper.

When no columns are specified:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    Statement.RETURN_GENERATED_KEYS
);
```

When a list of columns to return is provided:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    new String[] { "customer_id" }
);
```

After execution, keys are read via:

```java
ResultSet keys = statement.getGeneratedKeys();
```

With `useGeneratedKeys`, MyBatis orchestrates these steps and assigns values back onto the Mapper parameter. When `keyColumn` is set, the column name is used to request the appropriate generated keys instead of relying solely on the generic `RETURN_GENERATED_KEYS` request.

This leads to three consequences:

1. The driver must support the corresponding request and key-return mechanism.
2. The name in `keyColumn` must match how the driver identifies columns for that DBMS.
3. Simply adding `keyColumn` cannot fix every driver limitation, SQL syntax restriction, or trigger behavior.

Handling also depends on the chosen statement type. Examples in this lesson use `PreparedStatement`, which is MyBatis's standard default. Do not extrapolate the JDBC snippet above verbatim to every statement type or stored procedure.

## 4. Typical Case: The Key Column Is Not First in the Table

Consider a table where the `email` column is declared before the identity column:

```sql
CREATE TABLE customer (
    email VARCHAR(255) NOT NULL UNIQUE,
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

This example uses standard identity syntax supported by some DBMSs. When practicing, use schema syntax compatible with your project's database.

The SQL to insert a customer:

```sql
INSERT INTO customer (email, display_name)
VALUES (?, ?);
```

Some DBMS and driver combinations return only the key column. Some combinations may return multiple columns of the newly inserted row when generated keys are requested generically. With PostgreSQL, declaring the key column is especially important when the key is not the table's first column.

If the generated-keys result looks like:

| Position | Column Name | Illustrative Value |
| --- | --- | --- |
| 1 | `email` | `linh@example.com` |
| 2 | `id` | `42` |
| 3 | `display_name` | `Linh Nguyen` |

then declaring `keyProperty="id"` alone does not mean MyBatis will automatically find the second column by property name. Positional assignment may cause it to read the first column into `Long id`, resulting in a type-conversion error.

Even more dangerously, if the first column also happens to be a compatible numeric type, assignment may succeed without throwing an error while carrying a business-invalid value.

The desired configuration:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

`keyColumn="id"` instructs the driver to return the `id` column for the key-retrieval operation. There is no need to reorder table columns merely to satisfy an implicit application assumption.

## 5. Complete Example When Column Name Differs from Property Name

### 5.1. Schema and Java Object

Illustrative table:

```sql
CREATE TABLE customer_record (
    email VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

The Java object uses `id`, not `customer_id`:

```java
package com.example.customer;

public class Customer {
    private Long id;
    private String email;
    private String displayName;

    public Customer() {
    }

    public Customer(String email, String displayName) {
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

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

### 5.2. Mapper Interface

```java
package com.example.customer;

public interface CustomerMapper {
    int insert(Customer customer);
    Customer findById(Long id);
}
```

### 5.3. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerResult"
               type="com.example.customer.Customer">
        <id column="customer_id" property="id"/>
        <result column="email" property="email"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <insert id="insert"
            parameterType="com.example.customer.Customer"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="customer_id">
        INSERT INTO customer_record (email, display_name)
        VALUES (#{email}, #{displayName})
    </insert>

    <select id="findById"
            resultMap="customerResult">
        SELECT customer_id, email, display_name
        FROM customer_record
        WHERE customer_id = #{id}
    </select>
</mapper>
```

Two mappings both mention `customer_id` but perform two different tasks:

- `<id column="customer_id" property="id"/>` is used when reading rows from the `findById` query.
- `keyColumn="customer_id"` and `keyProperty="id"` are used when retrieving the key after `insert`.

A query's `resultMap` does not automatically configure key retrieval for a write statement.

### 5.4. Calling and Cross-Checking Data

```java
Customer customer = new Customer(
    "linh@example.com",
    "Linh Nguyen"
);

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        int rows = mapper.insert(customer);
        if (rows != 1 || customer.getId() == null) {
            throw new IllegalStateException("Valid key was not received");
        }

        Customer loaded = mapper.findById(customer.getId());
        if (loaded == null
                || !customer.getEmail().equals(loaded.getEmail())) {
            throw new IllegalStateException("Key does not point to the right customer");
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

The example assumes `SqlSessionFactory`, DataSource, and the Mapper are registered. Re-querying by ID verifies both "a key exists" and "the key belongs to the newly inserted row." Checking `id != null` alone is insufficient to catch cases where another numeric column was accidentally assigned.

## 6. `@Param` Changes `keyProperty`, Not Column Names

Suppose the Mapper names the parameter:

```java
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertNamed(@Param("customer") Customer customer);
}
```

Corresponding configuration:

```xml
<insert id="insertNamed"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Here:

```text
customer.id       path on the Java side
customer_id       column name on the database side
```

Do not write:

```xml
keyColumn="customer.customer_id"
```

intending to describe a path inside the Java object. `customer` in `@Param` is not a schema or table name at the JDBC layer.

Similarly, do not write `keyProperty="customer_id"` if the POJO only has an `id` property. Query underscore-to-camel-case conversion does not automatically fix this key-receiving target.

## 7. The `@Options` Annotation Has the Same Meaning

If using annotations instead of XML:

```java
package com.example.customer;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    @Insert("""
        INSERT INTO customer_record (email, display_name)
        VALUES (#{customer.email}, #{customer.displayName})
        """)
    @Options(
        useGeneratedKeys = true,
        keyProperty = "customer.id",
        keyColumn = "customer_id"
    )
    int insertNamed(@Param("customer") Customer customer);
}
```

Text blocks in the example require a Java version supporting this syntax; replace with a regular string when needed.

The column name remains `customer_id`, regardless of whether SQL is placed in XML or annotations. Do not register the same statement twice using both forms.

## 8. Where Can Drivers and DBMSs Differ?

`keyColumn` is a request sent through JDBC. The database and driver decide the actual level of support.

| Difference | Possible Impact |
| --- | --- |
| Returning one column vs. multiple columns by default | A configuration with `keyProperty` alone may work in one environment and fail in another |
| Support for requesting generated keys by column name | A driver may accept, restrict, or reject preparing statements with a column-name array |
| Handling of unquoted identifiers | Column names may be normalized to uppercase or lowercase |
| Identity, sequence, default, or trigger columns | Not every generated value is returned the same way |
| Multi-row inserts and batching | Key count, key order, and completeness of key return may differ |
| Upsert or conflict-ignoring statements | No new row may be inserted, or key results may differ from a simple `INSERT` |

Therefore, the right question is not just "does the DBMS support auto-increment keys?", but also:

> Given the application's exact SQL, schema, driver version, and execution mode, which columns does JDBC return and where does MyBatis assign them?

You can record environment details from JDBC metadata in diagnostic tools:

```java
DatabaseMetaData metadata = connection.getMetaData();

System.out.println(metadata.getDatabaseProductName());
System.out.println(metadata.getDatabaseProductVersion());
System.out.println(metadata.getDriverName());
System.out.println(metadata.getDriverVersion());
System.out.println(metadata.supportsGetGeneratedKeys());
```

`supportsGetGeneratedKeys()` shows whether the driver declares general support. A `true` value does not by itself prove that every SQL syntax, column list, or batch mode works as expected. Specific use cases still need testing.

### Column Names, Case Sensitivity, and Quotes

If the schema uses ordinary column names such as `customer_id`, start with that exact column name. If the schema uses quoted, case-sensitive identifiers, preserve the exact name and verify driver rules.

Do not treat `keyColumn` as a free-form SQL fragment. Values like `customer_id AS id`, `MAX(customer_id)`, or a Java path are not valid standard key-column declarations.

Also do not prepend a table or schema name to `keyColumn` by default. This value is passed to a JDBC API expecting column names; any use of qualified names depends on actual driver support.

## 9. Retrieving Multiple Generated Columns: Preserve Pairing and Order

MyBatis allows declaring multiple properties and multiple columns as comma-separated lists:

```xml
<insert id="insertWithGeneratedValues"
        useGeneratedKeys="true"
        keyProperty="id,externalCode"
        keyColumn="customer_id,external_code">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

This is a configuration example assuming:

- The schema generates `customer_id` and `external_code` via appropriate mechanisms.
- The POJO has two writable properties, `id` and `externalCode`.
- The driver supports returning both columns as requested.
- The result returned by the driver orders the columns to match the target properties.

Expected pairing:

| Position | Requested Column | Receiving Property |
| --- | --- | --- |
| 1 | `customer_id` | `id` |
| 2 | `external_code` | `externalCode` |

With the standard JDBC key retriever, MyBatis reads generated-keys columns positionally to assign into `keyProperty`. Do not assume it will use individual property names to reorder a scrambled column set.

If you swap `keyProperty` while keeping `keyColumn`, you may get a type-conversion error or wrong data. If you configure two properties while the driver only returns one column, assignment cannot succeed as intended either.

Only declare values the application genuinely needs and the driver is verified to support. When needing an object populated with many default or trigger-updated values, re-querying by key or using a DBMS-appropriate result-returning mechanism may be clearer.

## 10. Multi-Row Inserts, Batching, and the Limits of `keyColumn`

### 10.1. A Single Multi-Row `INSERT`

```java
int insertMany(@Param("customers") List<Customer> customers);
```

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES
    <foreach collection="customers" item="item" separator=",">
        (#{item.email}, #{item.displayName})
    </foreach>
</insert>
```

`keyColumn` still only specifies the column name to retrieve. It does not guarantee the driver will return one key for every element in the list, nor does it fix key-row ordering.

You must verify:

- Whether keys are present for all inserted rows.
- Whether the first key maps to the first customer and likewise for subsequent rows.
- Whether driver settings change behavior when optimizing multi-row writes.

Empty lists must be handled before calling the statement to avoid SQL with no `VALUES` groups.

### 10.2. `ExecutorType.BATCH`

When using batching, Mapper calls may only queue statements. Only after the batch executes—such as at `flushStatements()`—does MyBatis receive the JDBC results to process keys.

```java
for (Customer customer : customers) {
    mapper.insert(customer);
}

session.flushStatements();

for (Customer customer : customers) {
    if (customer.getId() == null) {
        throw new IllegalStateException("Not all keys received after batch");
    }
}
```

The snippet above illustrates the core of a batch session; session lifecycle, rollback, and commit must be fully managed around it.

Adding `keyColumn` does not make the ID appear immediately after each call if the statement has not run yet. Nor does it turn the Mapper method's return value in batch mode into the actual row count at queueing time.

Do not deduce the remaining keys by taking the first key and adding an index. That is an assumption not guaranteed by declaring `keyColumn`.

## 11. Diagnosing Incorrect or Missing Keys

### 11.1. First Determine Whether the Error Is at the Source or Target

The source is JDBC's generated-keys result. The target is the object and property MyBatis must update.

```text
Missing key or wrong column from JDBC
    -> check SQL, schema, driver, keyColumn

Right key present but not assigned to the right Java object
    -> check keyProperty, @Param, property type, writability

Key only appears late
    -> check batching and flush timing
```

For example, an error converting an email string into `Long` after `INSERT` suggests the first column of generated keys is not the expected key column. Meanwhile, an error reporting a missing `customerId` setter usually points directly to checking Java property names first.

### 11.2. Direct JDBC Check When Isolating an Issue

If it is unclear what the driver returns, write a small integration test using the application's exact DataSource and SQL:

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
            statement.setString(1, "jdbc-check@example.com");
            statement.setString(2, "JDBC Check");
            statement.executeUpdate();

            try (ResultSet keys = statement.getGeneratedKeys()) {
                ResultSetMetaData resultMetadata = keys.getMetaData();
                int columnCount = resultMetadata.getColumnCount();

                for (int index = 1; index <= columnCount; index++) {
                    System.out.println(
                        index + ": " + resultMetadata.getColumnLabel(index)
                    );
                }

                if (!keys.next()) {
                    throw new IllegalStateException("Driver returned no keys");
                }

                long generatedId = keys.getLong(1);
                if (keys.wasNull()) {
                    throw new IllegalStateException("JDBC key is NULL");
                }

                System.out.println("JDBC key: " + generatedId);
            }
        }
    } finally {
        connection.rollback();
    }
}
```

The example requires classes from `java.sql` and a configured DataSource. It uses rollback to keep this a behavioral probe, though the database's key-generation mechanism may still consume an ID value.

You can compare the column-name array probe against a probe using `Statement.RETURN_GENERATED_KEYS`, in two independent runs with appropriate input data. Comparing results reveals whether `keyColumn` alters the returned column set in that environment.

Do not put this manual JDBC probe into business flows alongside the Mapper. Its purpose is isolating driver behavior during diagnosis.

### 11.3. Common Errors Table

| Symptom | What to Check |
| --- | --- |
| Insert succeeds but ID is `null` | `useGeneratedKeys`, `keyProperty`, driver support, flush timing |
| Assigning ID causes type-conversion error from another column | Generated-keys column set, `keyColumn`, column order |
| Driver reports invalid column name | Actual column name, identifier quoting rules, support for column-name overload |
| Named parameter reports inability to locate key target | Prefix in `keyProperty`, such as `customer.id` |
| Key has a value but points to the wrong row | Order of returned columns/rows, parameter types, multi-column or batch configuration |
| Fails only after switching driver or DBMS | Generated-keys behavior changed; re-run integration tests |
| ID exists but subsequent query finds no row | Transaction, rollback, data-reading source; do not assume a `keyColumn` bug |

## 12. Transactions and Spring Boot Do Not Change Key Column Names

In a Spring Boot application integrated with MyBatis, the same `keyColumn` configuration is still declared in the XML statement or `@Options`. Spring managing the DataSource and transactions does not infer the key column name from entities.

The service layer can read the ID after calling the Mapper in standard execution mode:

```java
@Transactional
public Long createCustomer(String email, String displayName) {
    Customer customer = new Customer(email, displayName);
    customerMapper.insert(customer);

    if (customer.getId() == null) {
        throw new IllegalStateException("Missing ID after INSERT");
    }
    return customer.getId();
}
```

The example assumes the service is Spring-managed, the method is called through Spring's transaction mechanism, and the Mapper uses the DataSource participating in the transaction.

Keep two ideas separate:

- `keyColumn` selects the column to retrieve the generated value.
- The transaction determines whether data changes commit or roll back.

Rollback does not clear an ID already assigned onto the Java object. Thus, `id != null` is not proof that data was committed.

Additionally, query caching plays no part in selecting the key column for `getGeneratedKeys()`. Changing cache configuration is not a fix for a wrong `keyColumn`. If the application uses a custom Java key type, a `TypeHandler` may be needed to convert the value, yet the right column must still be received from JDBC first.

## 13. When `keyColumn` Is Not the Right Solution

Some needs go beyond selecting a generated-keys column:

| Need | Approach to Consider |
| --- | --- |
| Fetching a sequence before writing and using that key in `INSERT` | A pre-insert key strategy, such as `selectKey` appropriate for the DBMS |
| Receiving the entire record with multiple trigger/default-generated values | Re-query by key or map results from an appropriate returning-data syntax |
| Driver does not support generated keys for the SQL used | Another key-retrieval method supported by the DBMS and MyBatis version |
| Application pre-generates the ID | Pass the ID in SQL; do not ask the database to regenerate it if the design does not require it |
| Upsert statement that may insert or update | Clarify the outcome of each branch and test the key-return mechanism separately |

Do not configure multiple mechanisms simultaneously and hope MyBatis coordinates them according to business intent. In particular, do not add `selectKey` as an implicit fallback for generated keys on the same statement.

Do not use `SELECT MAX(customer_id)` to find the key of the newly inserted row. In environments with multiple connections, the maximum value may belong to another request. This is not a safe substitute when a driver does not return keys properly.

## 14. Tests Help Uncover Driver Dependencies

A test suite for key retrieval should run against the actual target DBMS for critical cases. An in-memory substitute database may behave differently when returning keys than the deployment environment.

Useful assertions:

1. Before inserting, `customer.id` has no value.
2. After the write statement executes, the ID is assigned with the right type.
3. Using that ID reads back the exact email inserted.
4. A key column that is not first in the table is still received accurately with `keyColumn`.
5. With `@Param`, the ID is assigned to the right object nested inside the parameter.
6. When using multi-row inserts or batching, each object receives its own key.

Illustrative JUnit test:

```java
Customer customer = new Customer(
    "key-column-test@example.com",
    "keyColumn Test"
);

assertNull(customer.getId());

int affectedRows = mapper.insert(customer);

assertEquals(1, affectedRows);
assertNotNull(customer.getId());

Customer persisted = mapper.findById(customer.getId());
assertNotNull(persisted);
assertEquals(customer.getEmail(), persisted.getEmail());
assertEquals(customer.getDisplayName(), persisted.getDisplayName());
```

This snippet requires database fixtures, a registered Mapper, and the test's transaction lifecycle. There is no need to assert the ID equals `1` or is sequential with the prior insert: ID contiguity is not something `keyColumn` guarantees.

When upgrading drivers, retain the non-first key column case and multi-row case if your project uses them. They catch assumptions that a test inserting only into tables with ID as the first column would miss.

## 15. Practice Exercise

Use the `customer_record` table with `email` declared before `customer_id`:

1. Write a Mapper that receives the key into `Customer.id`.
2. Explicitly declare `keyColumn="customer_id"` and `keyProperty="id"`.
3. Insert a customer, then re-query by ID to verify the email.
4. Change the method to `@Param("customer")`, keep the column name unchanged, and update the key-receiving path.
5. Inspect generated-keys metadata with a JDBC probe if needed to understand what the driver returns.
6. If the DBMS allows, compare configurations with and without `keyColumn`; describe actual results instead of assuming two environments behave alike.

You understand the material when you can explain why `keyProperty="customer.id"` can be right while `keyColumn="customer.id"` does not describe the same thing, and why placing the key column first in a table should never become an implicit Mapper requirement.

## 16. Key Takeaways

- `keyColumn` specifies the database column name to request via generated keys; `keyProperty` specifies the Java target.
- When a driver returns multiple columns or requires explicit key-column identification, `keyColumn` removes reliance on default selection.
- A key column not positioned first in a table warrants attention, especially with PostgreSQL generated-keys behavior.
- Assigning multiple values requires preserving the exact order between returned columns and target properties.
- `keyColumn` does not guarantee driver support for all statement types, multi-row inserts, or batching.
- Verifying by using the received ID to read back the exact record is more valuable than only asserting the ID is non-`null`.
- An assigned key must still be viewed in transaction context; it does not by itself prove commit succeeded.