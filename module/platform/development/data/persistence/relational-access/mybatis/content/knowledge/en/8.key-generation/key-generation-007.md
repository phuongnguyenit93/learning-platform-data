# Receiving Keys When Parameters Are Named with `@Param`

When a Mapper method uses `@Param`, the input object is placed under a name in MyBatis's parameter context. That name must appear in the right places in both the SQL and the key-receiving path. With `@Param("customer")`, the explicit configuration is typically `keyProperty="customer.id"`, while SQL data is read via `#{customer.email}`.

This lesson belongs to the **Key Generation** chapter of the **MYBATIS** module. The goal is to write SQL explicitly while still mapping consistently from Java parameters to JDBC statements and from generated keys back to the right object. The material connects Mappers, `SqlSession`, batching, transactions, and Spring Boot integration wherever they directly affect key retrieval.

## 1. The Issue That Appears When Adding `@Param`

Initially, a Mapper might take just one POJO:

```java
int insert(Customer customer);
```

Corresponding XML:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

The `Customer` object is the direct context for the paths above. Later, you name the parameter to make the SQL clearer:

```java
int insert(@Param("customer") Customer customer);
```

At that point, express paths starting from the declared name:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Both sets of configuration must be read together:

- `#{customer.email}`: reads data from the object to pass into SQL.
- `keyProperty="customer.id"`: writes the generated key back onto that object's property.

Updating only the SQL placeholders while leaving an ambiguous key-receiving path can cause the write statement to succeed while key assignment fails.

## 2. Parameter Model: The Name Is Part of the Path

With the method:

```java
int insert(@Param("customer") Customer customer);
```

you can picture the parameter context conceptually as:

```text
Statement parameter context
└── customer
    ├── id = null
    ├── email = "linh@example.com"
    └── displayName = "Linh Nguyen"
```

The key needs to be assigned to:

```text
customer -> id
```

Correspondingly:

```xml
keyProperty="customer.id"
```

MyBatis may also create internal aliases like `param1`, `param2`. The diagram above shows only the names explicitly declared by the Mapper contract. Do not rely on positional aliases when you already have explicit names via `@Param`.

Three names to distinguish:

| Name | Where Does It Belong? | Example |
| --- | --- | --- |
| Name in `@Param` | Root of MyBatis parameter path | `customer` |
| Java property name | Subsequent segment of the path | `id`, `displayName` |
| Database column name | SQL and key-column configuration | `id`, `display_name` |

`@Param` does not rename properties in the POJO and does not alter the table schema. It gives a name for MyBatis to access the Mapper method argument.

## 3. Deployable Baseline Example

### 3.1. Schema

The example uses identity syntax suitable for H2 for practice:

```sql
CREATE TABLE customer (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    source VARCHAR(30) NOT NULL DEFAULT 'WEB'
);
```

If using another DBMS, replace the generated-key declaration with compatible syntax. The MyBatis examples still follow the principle of omitting `id` from `INSERT` so the database generates it and JDBC retrieves the key.

The `source` column has a default value so the single-parameter example can insert just email and display name. Later multi-parameter examples will pass this column explicitly.

### 3.2. POJO Receiving the Key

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

`Long id` allows representing the "no key received yet" state with `null`. The object has a setter so MyBatis can assign the key after statement execution.

Do not assume this assignment works out of the box for an immutable DTO or a Java record containing a read-only ID field directly. The key target must be appropriately updatable.

### 3.3. Mapper Interface

```java
package com.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insert(@Param("customer") Customer customer);

    Customer findById(@Param("id") Long id);
}
```

The return value of `insert` is the affected row count in standard execution mode. The generated key resides on the `customer` object; it does not automatically become the method's return value.

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerResult"
               type="com.example.customer.Customer">
        <id column="id" property="id"/>
        <result column="email" property="email"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <insert id="insert"
            useGeneratedKeys="true"
            keyProperty="customer.id"
            keyColumn="id">
        INSERT INTO customer (email, display_name)
        VALUES (#{customer.email}, #{customer.displayName})
    </insert>

    <select id="findById" resultMap="customerResult">
        SELECT id, email, display_name
        FROM customer
        WHERE id = #{id}
    </select>
</mapper>
```

The example omits `parameterType` for the `@Param`-annotated statement. MyBatis resolves the parameter context when the Mapper is invoked. When arguments are named, that context is no longer simply a bare `Customer` at the root.

`resultMap` serves the `findById` query. It does not automatically decide where keys go after `insert`; the key target still must be described via `keyProperty`.

### 3.5. Calling via `SqlSession`

```java
Customer customer = new Customer(
    "linh@example.com",
    "Linh Nguyen"
);

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        int affectedRows = mapper.insert(customer);
        if (affectedRows != 1) {
            throw new IllegalStateException("Invalid inserted row count");
        }
        if (customer.getId() == null) {
            throw new IllegalStateException("ID was not received");
        }

        Customer loaded = mapper.findById(customer.getId());
        if (loaded == null
                || !customer.getEmail().equals(loaded.getEmail())) {
            throw new IllegalStateException("ID does not belong to the right customer");
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

The example assumes DataSource, `SqlSessionFactory`, and the Mapper are registered. Under standard execution, the key is assigned before the Mapper call returns. Having an ID and having a committed transaction remain two separate events.

## 4. Single Named Parameter: Write the Full Path

With a single parameter, MyBatis may in some cases infer the key-receiving object even when `keyProperty` has no prefix. However, when explicitly using `@Param`, writing the full path avoids relying on that inference and prepares for when additional arguments are added later.

Recommended configuration:

```java
int insert(@Param("customer") Customer customer);
```

```xml
keyProperty="customer.id"
```

Consistency matters more than making the path as short as possible. Anyone reading the Mapper can look at `customer.id` and immediately see which object will be mutated.

If you rename the annotation:

```java
int insert(@Param("entity") Customer customer);
```

update the paths to:

```xml
keyProperty="entity.id"
```

and:

```xml
VALUES (#{entity.email}, #{entity.displayName})
```

Keeping the Java variable named `customer` does not keep the name `customer` alive in the contract declared by `@Param("entity")`.

## 5. Multiple Parameters: Specify Exactly Which Object Receives the Key

Suppose besides the customer, the service also passes the registration source:

```java
int insertWithSource(
    @Param("customer") Customer customer,
    @Param("source") String source
);
```

The parameter context now has two branches:

```text
Statement parameters
├── customer
│   ├── id
│   ├── email
│   └── displayName
└── source
```

XML:

```xml
<insert id="insertWithSource"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name, source)
    VALUES (
        #{customer.email},
        #{customer.displayName},
        #{source}
    )
</insert>
```

Call:

```java
Customer customer = new Customer("an@example.com", "An");

int rows = mapper.insertWithSource(customer, "MOBILE");
Long generatedId = customer.getId();
```

Here `keyProperty="id"` does not express which branch in the parameter set owns `id`. Configuring `customer.id` resolves that ambiguity directly.

Do not use `keyProperty="source"` merely because it is a named parameter at the root level. `source` is a string input value, not a destination for the customer's key.

When multiple objects both have an `id` property, the prefix becomes even more critical:

```java
int insertWithContext(
    @Param("customer") Customer customer,
    @Param("context") RegistrationContext context
);
```

If the SQL inserts a customer row, the key target must be `customer.id`. Do not leave the configuration as bare `id` expecting MyBatis to figure out which object plays the primary business role.

## 6. Nested Paths: `command.customer.id`

A `@Param` name can point to an outer wrapper object that contains the object needing the key.

```java
public class CreateCustomerCommand {
    private final Customer customer;
    private final String source;

    public CreateCustomerCommand(Customer customer, String source) {
        this.customer = customer;
        this.source = source;
    }

    public Customer getCustomer() {
        return customer;
    }

    public String getSource() {
        return source;
    }
}
```

Mapper:

```java
int insertCommand(
    @Param("command") CreateCustomerCommand command
);
```

XML:

```xml
<insert id="insertCommand"
        useGeneratedKeys="true"
        keyProperty="command.customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name, source)
    VALUES (
        #{command.customer.email},
        #{command.customer.displayName},
        #{command.source}
    )
</insert>
```

Each segment of the path has a specific meaning:

| Segment | How MyBatis Accesses It |
| --- | --- |
| `command` | Name from `@Param` |
| `customer` | Readable property on `CreateCustomerCommand` |
| `id` | Writable property on `Customer` |

Call:

```java
Customer customer = new Customer("binh@example.com", "Binh");
CreateCustomerCommand command = new CreateCustomerCommand(
    customer,
    "PARTNER"
);

mapper.insertCommand(command);

Long id = command.getCustomer().getId();
```

The outer object does not need to replace the `customer` reference in order to set `customer.id`; the `Customer` instance itself is mutable. However, initialize all objects along the path beforehand. Do not design around the assumption that MyBatis will auto-instantiate a `null` nested object graph solely to receive a key.

The deeper the key-receiving path, the harder side effects become to reason about. If a command structure gets overly complex, pass the key-receiving object directly alongside auxiliary values as clearly named parameters.

## 7. `keyColumn` Does Not Follow `@Param` Paths

If the table uses column `customer_id` while the POJO still uses `id`, the configuration can be:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

This snippet assumes the corresponding table is `customer_record` with key column `customer_id`.

Distinguish:

```text
customer.id   -> path on Java parameter
customer_id   -> database column name
```

Do not write `keyColumn="customer.id"` to express the key destination. `@Param("customer")` does not define a table name, schema, or SQL alias.

Enabling `mapUnderscoreToCamelCase` also does not replace parameter prefixes. That is a different setting from identifying the object receiving generated keys.

## 8. Annotation-Based Configuration

The same contract can be written entirely on the interface:

```java
package com.example.customer;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    @Insert("""
        INSERT INTO customer (email, display_name, source)
        VALUES (
            #{customer.email},
            #{customer.displayName},
            #{source}
        )
        """)
    @Options(
        useGeneratedKeys = true,
        keyProperty = "customer.id",
        keyColumn = "id"
    )
    int insertWithSource(
        @Param("customer") Customer customer,
        @Param("source") String source
    );
}
```

Text blocks require a supporting Java version; if needed, use a regular SQL string.

Both `@Options.keyProperty` and XML's `keyProperty` attribute use property paths. They do not turn into column names simply because SQL resides in an annotation.

Do not redefine the same statement in XML if the method already has SQL annotations.

## 9. Named Lists: `customers.id`

A multi-row `INSERT` statement can accept a list alongside an auxiliary parameter:

```java
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertMany(
        @Param("customers") List<Customer> customers,
        @Param("source") String source
    );
}
```

XML:

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name, source)
    VALUES
    <foreach collection="customers" item="item" separator=",">
        (#{item.email}, #{item.displayName}, #{source})
    </foreach>
</insert>
```

There are two easily confused names:

- `customers`: the list name in the statement parameters, declared via `@Param`.
- `item`: the iteration variable existing only inside `<foreach>` while building SQL.

`keyProperty="customers.id"` specifies the key destination on the elements of the list. Do not change it to `item.id` merely because placeholders inside the loop use `item.email`.

Call:

```java
List<Customer> customers = List.of(
    new Customer("ha@example.com", "Ha"),
    new Customer("minh@example.com", "Minh")
);

int rows = mapper.insertMany(customers, "IMPORT");

for (Customer customer : customers) {
    if (customer.getId() == null) {
        throw new IllegalStateException("A customer did not receive an ID");
    }
}
```

Although `List.of` does not permit structural changes, the `Customer` objects inside can still be assigned IDs.

Conditions to confirm:

1. The DBMS accepts the multi-row `VALUES` syntax used.
2. The JDBC driver returns enough keys for the rows actually inserted.
3. Returned key order matches list assignment.
4. Your MyBatis version and driver support that specific execution path.

`@Param` solves naming and locating the right list; it does not magically give a driver multi-key return support. Verify by reading back each ID and matching each element's email.

Empty lists must be handled before calling the Mapper. Do not infer missing keys by adding offsets to the first key.

## 10. Batching with Named Parameters

With `ExecutorType.BATCH`, calling a Mapper method may only queue the command into the batch. Key assignment happens when the batch actually executes and JDBC returns generated keys.

```java
List<Customer> customers = new ArrayList<>();
customers.add(new Customer("lan@example.com", "Lan"));
customers.add(new Customer("nam@example.com", "Nam"));

try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        for (Customer customer : customers) {
            mapper.insertWithSource(customer, "BATCH_IMPORT");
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

The example requires `java.util.List`, `java.util.ArrayList`, `ExecutorType`, and `SqlSession`, along with MyBatis configuration registering the Mapper.

`keyProperty="customer.id"` retains the same meaning on each call. What changes is when the statement executes.

Rules to uphold:

- Do not assume the ID is present immediately after each call in the batch loop.
- Do not treat the provisional return value of a write call in batch mode as the actual row count of each command.
- Use a distinct `Customer` object for each row that needs a key.
- Read IDs after `flushStatements()` or after an appropriate execution point.
- `flushStatements()` is not `commit`; later errors can still roll back the transaction.

Do not reuse the same `Customer`, change its email, and call repeatedly expecting an independent set of IDs. Parameter objects must keep a clear 1-to-1 correspondence with pending statements.

## 11. Designs That Do Not Receive Keys as Expected

### 11.1. Passing a `Long` Variable and Expecting It to Change

A misleading design example:

```java
Long generatedId = null;
mapper.insertRaw("a@example.com", generatedId);
```

expecting that after the call, the local variable `generatedId` will hold the key.

Java passes arguments by value and `Long` is immutable. Do not design Mappers hoping to mutate a caller's local variable through a scalar parameter like that. Updating a value inside an internal parameter map does not change an external variable outside the method.

Use an object carrying a writable property:

```java
Customer customer = new Customer("a@example.com", "A");
mapper.insert(customer);
Long generatedId = customer.getId();
```

### 11.2. Changing the Return Type to `Long` Expecting the ID

```java
Long insert(@Param("customer") Customer customer);
```

Merely changing the return type to a supported numeric type does not turn the affected row count into the generated key. With standard write statements, distinguish:

```java
int rows = mapper.insert(customer);
Long id = customer.getId();
```

If a service API needs to return the key, the service reads it from the object after the Mapper runs:

```java
public Long create(Customer customer) {
    customerMapper.insert(customer);
    if (customer.getId() == null) {
        throw new IllegalStateException("Key was not received");
    }
    return customer.getId();
}
```

Transaction boundaries must be managed appropriately outside or on this service method.

### 11.3. Using Positional Aliases Instead of Contract Names

A setting like `keyProperty="param1.id"` exposes a dependency on argument ordering. When the method is refactored, maintainers may not realize a positional alias is used for key assignment.

If you have already defined `@Param("customer")`, use `customer.id`. Renaming or changing the Mapper signature still requires updating related paths, but a named contract is much easier to read and cross-check.

### 11.4. Renaming the Java Variable While Thinking `@Param` Changed

```java
int insert(@Param("customer") Customer entity);
```

The name used in XML remains `customer`. The Java variable name `entity` does not replace the annotation's value. When debugging, read the exact string inside `@Param`.

## 12. Transactions and Spring Boot

When MyBatis is integrated with Spring Boot, key retrieval is still performed by the Mapper and JDBC. Spring transaction management does not automatically fix a `keyProperty` missing its prefix.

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
            throw new IllegalStateException("Missing ID after INSERT");
        }
        return customer.getId();
    }
}
```

The example assumes the Mapper is registered and participates in Spring's DataSource and transaction manager, and the service method is invoked via Spring's transaction proxy.

In standard execution mode, the service can read the ID after calling the Mapper. However, if the transaction rolls back, MyBatis does not reset the ID on the Java object back to `null`.

```text
Database generates ID
        -> MyBatis sets customer.id
        -> subsequent business logic fails
        -> transaction rolls back
        -> customer.id in memory may still retain a value
```

Do not use `customer.getId() != null` to conclude that data was committed. If an outer transaction wraps it, final confirmation occurs when the outer transaction completes.

## 13. Diagnosing Along the Key Path

When a key is not assigned, stepping layer by layer avoids editing the wrong thing:

```text
Has the SQL executed?
       |
       v
Did the driver return the right key?
       |
       v
Is the @Param name correct?
       |
       v
Does keyProperty point to the right object and property?
       |
       v
Can the property accept that value type?
```

| Symptom | What to Check |
| --- | --- |
| Error saying parameter `customer` not found | Actual `@Param` value, placeholder names, and `keyProperty` name |
| Multiple parameters but cannot locate key-receiving object | Use a full path such as `customer.id` |
| Object found but missing key-receiving property | Name `id`, getter/setter, and type on the POJO |
| SQL inserts row but ID stays `null` | `useGeneratedKeys`, `keyColumn`, driver, batching, and flush timing |
| Returns `1` when expecting a different ID | Distinguish affected row count from generated key property |
| ID assigned to the wrong object | Cross-check prefix in `keyProperty` against `@Param` |
| List receives only partial keys | List path and driver's multi-key return support |
| ID exists but re-query finds no row | Transaction, rollback, and read source; do not look only at parameter paths |

`resultMap` and caching do not govern input parameter names for generated keys. If the ID is a custom Java type, a `TypeHandler` may be involved in value conversion, yet it does not replace specifying the right path `customer.id`.

If suspecting the driver, test against the deployment environment's exact DBMS and driver. If suspecting the path, start with a simple POJO with `Long id`, one named parameter, and a single `INSERT` to isolate the mistake.

## 14. Testing the Named-Parameter Contract

Mocking a Mapper does not prove MyBatis can resolve `customer.id`. This feature needs integration tests with real XML or annotations, a real database, and the real driver for the target environment.

A minimal JUnit verification can look like:

```java
Customer customer = new Customer(
    "param-key-test@example.com",
    "Param Test"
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

This illustrative snippet requires database fixtures, a session, and the test suite's transaction lifecycle.

If your project uses the corresponding signatures, add cases for:

- A single POJO with `@Param("customer")`.
- A POJO alongside a scalar like `source`, verifying the ID is assigned only to the customer.
- A command nesting a `Customer`, verifying `command.customer.id` is updated.
- A named list, matching each ID against each element's email.
- Batching, verifying IDs after statements have been flushed.

Do not assert the ID must equal `1` or be consecutive with the previous ID. You need to prove the key matches the right row, not that the key generator has no gaps.

Whenever renaming `@Param`, re-run key-retrieval tests, not just SQL input-reading tests. Updating placeholders accurately does not automatically mean `keyProperty` was updated too.

## 15. Practice Exercise

Use the `customer` schema from the baseline example and complete step by step:

1. Create a Mapper accepting `@Param("customer") Customer customer` and configure `customer.id`.
2. Insert a customer, recording the row count and ID separately.
3. Add a `@Param("source") String source` parameter while keeping the key target on the customer.
4. Rename the annotation from `customer` to `entity`, updating both SQL and `keyProperty`.
5. Add a method accepting a nested command, receiving the key into `command.customer.id`.
6. If the DBMS and driver support it, insert a list and verify each ID points to the right email.
7. Try batching and observe keys after `flushStatements()`.

You complete the exercise when you can explain where the key-receiving path starts, which object each segment in the path represents, and why the `<foreach>` loop variable does not automatically become the root name for key assignment.

## 16. Key Takeaways

- `@Param` names an argument in MyBatis's parameter context.
- With `@Param("customer")`, use an explicit path such as `keyProperty="customer.id"`.
- Multiple parameters require explicitly specifying which object receives the key.
- Column names in `keyColumn` are independent of parameter names and Java properties.
- With named lists, the key-receiving path uses the list name like `customers.id`; the `item` variable of `<foreach>` is for building SQL.
- The key is assigned onto the object, while the write Mapper returns the row count per execution mode.
- Batching changes when keys become available; rollbacks may leave the ID on the object even though data was not committed.