# Retrieving Keys via `useGeneratedKeys`

When the database generates a primary key for a new record, the application often needs to use that key immediately after the `INSERT` statement: returning the resource ID to the caller, creating child records, or reloading the newly saved data. With MyBatis, `useGeneratedKeys` instructs JDBC to return the generated key and map it back into the Mapper's parameter object.

This lesson belongs to the **Key Generation** chapter in the **MYBATIS** module. The focus is on explicitly writing SQL statements, declaring the right target to receive the key, and understanding when the key becomes available when using `SqlSession`, transactions, and batching. This key-retrieval mechanism is part of consistent parameter and result mapping; it does not replace transaction design or verifying JDBC driver behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

- Configure `useGeneratedKeys`, `keyProperty`, and `keyColumn` for an `INSERT` statement.
- Distinguish the affected row count from the generated primary key.
- Receive keys into a POJO, a `@Param`-annotated parameter, or a list of records.
- Determine when to read keys during standard execution, batch execution, and rollbacks.
- Diagnose cases where the key remains `null`, is assigned to the wrong object, or only part of a list receives keys.

## 2. Where Does MyBatis Get the Key From?

The standard processing flow can be visualized as follows:

```text
Application creates Customer with id = null
                 |
                 v
Mapper executes INSERT using PreparedStatement
                 |
                 v
Database inserts row and generates id
                 |
                 v
JDBC driver provides generated keys
                 |
                 v
MyBatis reads the key and assigns it to customer.id
                 |
                 v
Application reads customer.getId()
```

Three components participate together:

| Component | Responsibility |
| --- | --- |
| Database | Generates the key according to the table definition, such as identity or auto-increment |
| JDBC driver | Exposes the key via JDBC's generated-keys mechanism |
| MyBatis | Requests the driver to return the key, reads the result, and assigns it to the declared property |

`useGeneratedKeys` does not create an ID generation algorithm in Java. Nor does it add an auto-increment column to the table. If the schema does not generate a key and the SQL does not supply an appropriate key, simply adding this attribute to the Mapper will not solve the problem.

One point to remember: **the key is assigned back onto the input parameter**. It does not automatically turn the Mapper method's return value into the ID.

## 3. Baseline Example: Inserting a Customer and Receiving the ID

### 3.1. Table with a Database-Generated Key

The example uses identity syntax compatible with H2 to make setting up a practice environment easy:

```sql
CREATE TABLE customer (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL
);
```

If using another database management system, use that DBMS's generated-key column declaration. The MyBatis mapping below still follows the same principle: omit the `id` column from `INSERT` and retrieve the key returned by the driver.

### 3.2. Parameter Object with a Key-Receiving Property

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

`Long` allows representing the "no key yet" state with `null`. If `long` is used, the default value `0` can easily be mistaken for an existing ID. The property type must accommodate the key column's value range; avoid using `Integer` for a column that may grow beyond the 32-bit integer limit.

The setter clarifies how MyBatis writes the key into the object. In this example, use a POJO whose properties can be updated. Do not assume that Java records, immutable objects, or constructor-only objects will automatically receive keys in the same way.

### 3.3. Mapper Interface

```java
package com.example.customer;

public interface CustomerMapper {
    int insert(Customer customer);
}
```

The method returns `int` to represent the affected row count in standard execution mode. The key is received via `customer.id`.

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <insert id="insert"
            parameterType="com.example.customer.Customer"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="id">
        INSERT INTO customer (email, display_name)
        VALUES (#{email}, #{displayName})
    </insert>
</mapper>
```

Key points:

- `namespace` matches the fully qualified interface name.
- `id="insert"` matches the Mapper method name.
- The SQL omits `id` because the schema is responsible for generating it.
- `#{email}` and `#{displayName}` read values from the Java object using JDBC parameters.
- `keyProperty="id"` specifies the Java property to update.
- `keyColumn="id"` specifies the key column name in the database.

Do not change `#{...}` to `${...}` to handle generated keys. `${...}` injects raw text directly into SQL and is unnecessary in this example.

### 3.5. Calling via `SqlSession`

Assume `SqlSessionFactory` is already configured with an appropriate DataSource, Mapper, and transaction setup:

```java
Customer customer = new Customer(
    "linh@example.com",
    "Linh Nguyen"
);

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    int affectedRows = mapper.insert(customer);

    if (affectedRows != 1) {
        throw new IllegalStateException("Invalid inserted row count");
    }
    if (customer.getId() == null) {
        throw new IllegalStateException("Generated key was not received");
    }

    Long generatedId = customer.getId();
    System.out.println("Received ID: " + generatedId);

    session.commit();
}
```

Under standard execution, after `mapper.insert(customer)` completes successfully, MyBatis has already had the chance to assign the key to `customer.id`. The key can be read before `commit`, but the data only becomes a confirmed result when the transaction commits successfully.

The example uses `openSession(false)` to make disabling auto-commit explicit. If an error occurs before `commit`, the session must be closed and the uncommitted transaction must be rolled back according to the session lifecycle. In complex business code, express the rollback branch explicitly or delegate transaction management to Spring.

## 4. Understanding the Three Configuration Attributes Correctly

| Attribute | Meaning | Value in Example |
| --- | --- | --- |
| `useGeneratedKeys` | Enables key retrieval via JDBC's generated-keys mechanism | `true` |
| `keyProperty` | Property or property path in the Java parameter that should receive the key | `id` |
| `keyColumn` | Name of the key column provided by the database or driver | `id` |

### 4.1. `keyProperty` Belongs to Java

If Java uses the name `customerId` while the table uses `customer_id`, the configuration must distinguish the two names:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customerId"
        keyColumn="customer_id">
    INSERT INTO customer (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

This snippet assumes the Java object has a writable property named `customerId` and the table has a key column `customer_id`. Do not change the names in the baseline example; keep the POJO with `id` only.

`keyProperty` is neither a `SELECT` alias nor a default column name inferred from a `resultMap`.

### 4.2. `keyColumn` Belongs to the Database

Some database and driver combinations work fine when omitting `keyColumn`. Some cases require specifying the column explicitly, especially when the driver returns multiple columns or the key column position does not match default assumptions. With PostgreSQL, specifying the key column may be necessary when the key column is not the first column in the table's column list.

Declare `keyColumn` with the actual column name and verify on the target DBMS. Do not assume all drivers support requesting keys by column name identically.

### 4.3. `useGeneratedKeys` Is Not `resultMap`

`resultMap` maps query result rows into objects. `keyProperty` specifies where MyBatis assigns the key after writing data. The two mechanisms serve two different stages.

For example, configuring `display_name` to map to `displayName` when reading customers does not declare where to receive the key when inserting a customer. Enabling `mapUnderscoreToCamelCase` will not fix a misspelled `keyProperty` either.

## 5. Is the Mapper Return Value the ID?

Consider the call:

```java
int affectedRows = mapper.insert(customer);
Long generatedId = customer.getId();
```

In standard mode:

- `affectedRows` is the number of rows affected according to statement execution.
- `generatedId` is the key assigned onto the parameter.

For example, the first command might insert one row with ID `57`. The return value of `insert` is still typically `1`, while `customer.getId()` is `57`.

Changing the signature to:

```java
Long insert(Customer customer);
```

does not make MyBatis automatically return the generated key. With supported numeric return types for write statements, that value still reflects the affected row count. Do not build business APIs on this misconception.

If the service layer needs to return the ID to its caller, write it explicitly:

```java
public Long createCustomer(Customer customer) {
    customerMapper.insert(customer);

    Long id = customer.getId();
    if (id == null) {
        throw new IllegalStateException("Missing ID after INSERT");
    }
    return id;
}
```

This method must be invoked within an appropriate transaction boundary. Returning an ID does not by itself prove the transaction has committed; commit timing depends on where transactions are managed.

## 6. When Parameters Are Named with `@Param`

Parameter names change the path that MyBatis sees. If wrapping the parameter under the name `customer`, use the full path for both SQL and the key destination.

```java
package com.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertNamed(@Param("customer") Customer customer);
}
```

```xml
<insert id="insertNamed"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Here:

```text
customer          parameter name declared by @Param
customer.id       path to the property receiving the key
customer.email    path reading data for the INSERT statement
```

Full paths are especially important when a method has multiple parameters:

```java
int insertForTenant(
    @Param("customer") Customer customer,
    @Param("tenantId") Long tenantId
);
```

If the table also has `tenant_id`, the mapping can be:

```xml
<insert id="insertForTenant"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (tenant_id, email, display_name)
    VALUES (#{tenantId}, #{customer.email}, #{customer.displayName})
</insert>
```

The multi-parameter example assumes the schema has added `tenant_id`. Do not run this SQL verbatim against the three-column baseline table.

Do not use `keyProperty="tenantId"` if the key to retrieve belongs to `customer.id`. Having a parameter name available in the method does not make that parameter the key destination.

## 7. Annotation-Based Configuration

If a project places SQL directly on the Mapper, the equivalent configuration can be written as:

```java
package com.example.customer;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;

public interface CustomerMapper {
    @Insert("""
        INSERT INTO customer (email, display_name)
        VALUES (#{email}, #{displayName})
        """)
    @Options(
        useGeneratedKeys = true,
        keyProperty = "id",
        keyColumn = "id"
    )
    int insert(Customer customer);
}
```

The example uses Java text blocks. If the project's Java version does not support text blocks, standard string concatenation can be used.

With `@Param("customer")`, update both the SQL to `#{customer.email}`, `#{customer.displayName}` and the configuration to `keyProperty = "customer.id"`.

Choose one place to declare the statement for a given method. Do not register the same statement redundantly in both XML and annotations.

## 8. Does Dynamic SQL Change Key Retrieval?

Dynamic SQL only changes the statement's text and parameters. If the resulting `INSERT` statement still generates a key and the driver returns the key properly, the destination is still determined by `keyProperty`.

For example, passing `display_name` only when present, provided the schema allows a default or `NULL` for that column:

```xml
<insert id="insertDynamic"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer
    <trim prefix="(" suffix=")" suffixOverrides=",">
        email,
        <if test="displayName != null">
            display_name,
        </if>
    </trim>
    <trim prefix="VALUES (" suffix=")" suffixOverrides=",">
        #{email},
        <if test="displayName != null">
            #{displayName},
        </if>
    </trim>
</insert>
```

The baseline table in section 3 declares `display_name NOT NULL` with no default value. Therefore, with that schema, always supply `displayName`, or adjust the schema appropriately before testing the column-omitting branch.

Do not add `id = null` into `INSERT` just because you want a generated key. Omitting the key column versus passing `NULL` can have different meanings across DBMSs and identity types.

## 9. Inserting Multiple Rows with One SQL Statement

A multi-row `INSERT` statement can use `<foreach>`:

```java
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertMany(@Param("customers") List<Customer> customers);
}
```

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES
    <foreach collection="customers" item="customer" separator=",">
        (#{customer.email}, #{customer.displayName})
    </foreach>
</insert>
```

Here `keyProperty="customers.id"` directs MyBatis to the `id` property of each element in the `customers` parameter list. `customer` in `item="customer"` is only the loop variable when building SQL; it is not the root parameter name to use arbitrarily as the key-receiving prefix.

Invocation:

```java
List<Customer> customers = List.of(
    new Customer("an@example.com", "An"),
    new Customer("binh@example.com", "Binh")
);

int affectedRows = mapper.insertMany(customers);

for (Customer customer : customers) {
    if (customer.getId() == null) {
        throw new IllegalStateException("A record did not receive an ID");
    }
}
```

A list created with `List.of` does not permit structural modification, but the `Customer` elements in the example remain objects whose `id` can be updated.

Conditions to verify before applying this approach:

1. The database accepts the `INSERT ... VALUES (...), (...)` syntax being used.
2. The driver returns enough keys for the number of rows inserted.
3. The order of keys returned by the driver corresponds to the input order according to the supported behavior of that database and driver combination.
4. The MyBatis version and driver in use assign keys across the entire list.

Do not extrapolate that an example running well on one driver will behave the same on all drivers. Integration testing on the actual DBMS is required, especially when triggers, upserts, or driver batch-optimization options are involved.

Do not invoke the statement with an empty list: the SQL will have no value groups. The service layer should return early or reject invalid input before calling the Mapper.

Do not deduce subsequent row IDs by adding `1` to the first ID. Sequences, auto-increment, triggers, concurrent inserts, and increment settings can make IDs non-contiguous.

## 10. Distinguishing Multi-Row Inserts from `ExecutorType.BATCH`

Both techniques may aim at writing multiple records, but they use different mechanisms:

| Technique | How Commands Are Sent | When to Check Keys |
| --- | --- | --- |
| Single multi-row `INSERT` | One SQL statement containing multiple `VALUES` groups | After the statement executes successfully |
| `ExecutorType.BATCH` | Multiple statement calls queued into a JDBC batch | After the batch has executed, typically via `flushStatements()` or `commit()` |

Batch example reusing the `insert` statement from section 3:

```java
import java.util.ArrayList;
import java.util.List;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

List<Customer> customers = new ArrayList<>();
customers.add(new Customer("ha@example.com", "Ha"));
customers.add(new Customer("minh@example.com", "Minh"));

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
                throw new IllegalStateException("Batch did not return all keys");
            }
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Important points:

- Do not read the ID immediately after each `mapper.insert` call inside the loop and assume it is already present.
- The return value of a write call in batch mode must not be used as the actual row count of each command at queueing time.
- `flushStatements()` executes pending commands; it does not mean the transaction has committed.
- Receiving keys after flush still depends on driver support for batch generated keys.
- Each row should use a distinct parameter object. Repeatedly mutating and passing the same object into a batch can cause subsequent key assignments not to correspond to the objects the application intended to retain.

If you need the parent record's ID immediately to create child records, ensure the parent creation command has executed and its key has been received before constructing child write commands. With batching, that may require flushing at an appropriate boundary and affects performance gains.

## 11. Key Is Present but Transaction Rolls Back

Key generation and commit status are two separate pieces of information:

```text
INSERT succeeds
       |
       +--> customer.id has been assigned
       |
       v
Next command fails
       |
       v
ROLLBACK
       |
       +--> The row is no longer in a committed transaction
       +--> customer.id in memory may still retain the old value
```

MyBatis does not reset `customer.id` back to `null` upon rollback. Properties on Java objects are not database-managed copies tied to transactions.

Practical consequences:

- Do not use `id != null` as proof that a customer was durably persisted.
- Do not publish a success outcome to another system solely based on having received an ID.
- When retrying an operation, construct input objects appropriate for the new attempt; do not accidentally treat an old ID as an existing record.
- Do not write tests assuming IDs are always contiguous or start at `1`. Key-generation mechanisms can consume values even when a transaction rolls back.

In a Spring Boot application, Mappers typically participate in Spring-managed transactions:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional
    public Long create(String email, String displayName) {
        Customer customer = new Customer(email, displayName);
        customerMapper.insert(customer);

        if (customer.getId() == null) {
            throw new IllegalStateException("Generated key was not received");
        }
        return customer.getId();
    }
}
```

The example assumes MyBatis is integrated with Spring's DataSource and transaction manager, the Mapper is registered, and the service method is invoked through a transaction proxy. Do not manually open a separate `SqlSession` inside this method. If an outer transaction wraps it, the final commit may happen when the outer transaction finishes.

## 12. What `useGeneratedKeys` Does Not Automatically Fetch

Suppose the table also has columns:

```sql
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
status VARCHAR(20) DEFAULT 'ACTIVE'
```

Receiving `id` does not mean the `createdAt` and `status` properties on the Java object have been populated. What gets populated depends on the columns returned and the specific key-retrieval configuration; the example in this lesson only requests the `id` column.

If an API needs the full post-save state, a clear approach is to query again using the newly received key:

```java
customerMapper.insert(customer);
Customer saved = customerMapper.findById(customer.getId());
```

The `findById` method needs a corresponding query statement and result mapping. The re-read operation should run within the same transaction context if the business logic needs to see the newly written data.

Some DBMSs support returning data directly from write statements using dedicated syntax such as `RETURNING` or `OUTPUT`. That is a different mapping approach requiring configuration suitable for the DBMS and MyBatis version; do not simply add the syntax to `INSERT` and assume `useGeneratedKeys` will map an arbitrary result object.

If the key must be fetched before `INSERT`, or if the driver does not provide generated keys as needed, consider an alternative strategy such as `<selectKey>`. Choose one clear mechanism per statement. Do not combine `<selectKey>` with `useGeneratedKeys` assuming the two mechanisms complement each other.

## 13. Common Pitfalls

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `insert` returns `1` but `id` remains `null` | Key retrieval not enabled, wrong `keyProperty`, driver does not return keys, or batch not yet flushed | Check the actual statement and execution timing |
| Error saying key-receiving property not found | Misspelled `keyProperty` or missing parameter prefix | Cross-check POJO, `@Param`, and XML path |
| Only one element in a list has an ID | Driver did not return all keys or list mapping is incorrect | Test multi-row/batch with the exact driver; do not fill IDs by addition |
| Property receives a value that is not the expected key | Driver returned another column or target key column not specified | Declare `keyColumn` accurately; check schema and returned columns |
| Overflow or type conversion error | Java type incompatible with key column type and range | Choose an appropriate target type, such as `Long` for large numeric keys |
| ID is present but record cannot be found later | Transaction not committed, rolled back, or reading from a connection that cannot see uncommitted data | Check transaction boundaries and the read connection |
| Works on H2 but fails in deployment environment | Generated keys behavior or SQL syntax differs across DBMSs | Run integration tests on the target DBMS |
| Batch fails at `flushStatements` even though earlier Mapper calls succeeded | Statements are only executed at flush time | Handle errors and rollback at the batch execution boundary |

When diagnosing, trace from concrete facts:

1. Which Mapper statement is actually being called?
2. Does the final SQL omit the identity column as required by the schema?
3. Which object is passed in and where should the key be received?
4. Has the statement executed or is it only queued in a batch?
5. Does the driver return keys for that exact statement form?
6. Did the transaction commit or roll back?

Do not randomly edit `resultMap`, caching, or query SQL before identifying where the failure lies. Caching is not a key-generation source. A `TypeHandler` may be involved if the key type is a custom Java type, but it does not replace the driver providing the key and `keyProperty` pointing to the right object.

## 14. Required Behavior Tests in a Project

Mocking a Mapper only proves your code calls a method. It does not prove JDBC returns the key or MyBatis assigns it properly. For this feature, integration tests provide the appropriate evidence.

A minimal test should perform:

```text
Create a new Customer with id = null
    -> Call INSERT
    -> Assert row count according to execution mode
    -> Assert id is not null
    -> SELECT by the received id
    -> Verify email and displayName match the right customer
```

Example test snippet with JUnit, assuming the test has opened a standard `SqlSession` and registered the required statements:

```java
Customer customer = new Customer(
    "test-generated-key@example.com",
    "Test Customer"
);

assertNull(customer.getId());

int rows = mapper.insert(customer);

assertEquals(1, rows);
assertNotNull(customer.getId());

Customer loaded = mapper.findById(customer.getId());
assertNotNull(loaded);
assertEquals(customer.getId(), loaded.getId());
assertEquals(customer.getEmail(), loaded.getEmail());
```

This is an illustrative snippet requiring database fixtures, a `findById` Mapper, and the test suite's transaction lifecycle. Do not hardcode an expected ID such as `1L` if what you need to verify is receiving the correct key for the newly inserted row.

Scenarios to expand when used by the project:

- A single parameter named with `@Param`.
- Multiple parameters where the key must be assigned to the right object.
- Two or more rows in one `INSERT`, verifying each ID maps to the right email.
- Flushed batch, verifying every object receives a key and queries back the right record.
- Rollback after receiving a key, verifying the object may retain the ID while the data is not durably persisted.
- Concurrent inserts from multiple connections, verifying each request receives its own key.

Do not use `SELECT MAX(id)` as a substitute for key retrieval. In a system with multiple transactions, the maximum value may belong to another request's record. Reading the key via the executing statement and connection prevents this class of error.

## 15. Practice Exercise

Create the `customer` table and object as in the baseline example, then execute step by step:

1. Write the XML Mapper with `useGeneratedKeys="true"`, `keyProperty="id"`, and `keyColumn="id"`.
2. Insert a customer, recording the affected row count and ID separately.
3. Add a query statement by ID to verify the key belongs to the inserted email.
4. Change the method to `insertNamed(@Param("customer") Customer customer)` and update parameter paths accordingly.
5. Insert two customers using a multi-row `INSERT`; verify each element's ID and email.
6. Try the same single-row statement in `ExecutorType.BATCH`, reading IDs after `flushStatements()`.
7. Roll back a successful insert and observe the difference between the Java object's state and committed data.

You have mastered the exercise when you can explain why `insert` usually returns `1`, why the ID resides on the parameter object, and why having an ID is not sufficient to conclude the transaction committed.

## 16. Key Takeaways

- `useGeneratedKeys` uses JDBC's generated-keys mechanism to retrieve database-generated keys.
- `keyProperty` is a Java property path; `keyColumn` is a database column name.
- The return value of a write Mapper does not automatically become the ID.
- With `@Param`, explicitly specify the key-receiving object with a path such as `customer.id`.
- Multi-row inserts and batching must be tested with the exact DBMS and JDBC driver in use.
- In batch mode, only expect keys after the statements have executed.
- The key on the Java object may remain intact after a rollback; only commit confirms the transaction outcome.