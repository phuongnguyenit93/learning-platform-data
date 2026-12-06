# Distinguishing MyBatis from Raw JDBC and ORM

When a Java application needs to work with a relational database, raw JDBC, MyBatis, and ORM can all read and write the same tables. The key differences lie in what work the developer performs manually, how the application expresses queries, and how data is managed after querying.

In the Overview chapter of the MYBATIS module, this lesson helps you pinpoint where MyBatis sits: a SQL mapping framework that lets you actively write SQL and map parameters and results to Java objects. From there, you have a basis for choosing a tool and understanding why concepts such as Mapper, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, and batching appear in MyBatis.

After this lesson, you will be able to:

- Distinguish the JDBC API, a SQL mapper, and an ORM, as well as distinguish JPA from Hibernate.
- Compare three implementations of the same data read/write requirement.
- Explain why an object returned by MyBatis does not automatically have change tracking like a managed ORM entity.
- Choose an approach based on the data model, queries, and transactions rather than on claims about "which tool is always faster."

## 1. What Part of the Job Does Each of the Three Approaches Solve?

### Raw JDBC: Working with the Database Access API

JDBC is Java's standard API for working with databases through a JDBC driver. Familiar objects include `Connection`, `PreparedStatement`, and `ResultSet`.

When using raw JDBC, you typically perform the sequence of tasks manually:

1. Obtain or open a connection.
2. Write SQL and create a statement.
3. Bind parameters in the right positions with the right types.
4. Execute the SQL.
5. Read each row and column and construct Java objects.
6. Close resources and coordinate commit or rollback according to transaction boundaries.

JDBC offers fine-grained control, but repetitive operations also live in application code. Using a connection pool helps manage connections more efficiently; it does not write queries or map a `ResultSet` for you.

### MyBatis: Mapping the SQL Statements You Write

MyBatis is a SQL mapper. You define data access operations through Mappers, supply SQL via XML or annotations, and describe how to bind parameters and map results.

MyBatis handles much of the repetitive work around JDBC: preparing statements, binding parameters, executing, and building results per configuration. When Java types and JDBC types need custom conversion rules, `TypeHandler` is the appropriate extension point.

What MyBatis keeps at the center is still the SQL statement. The framework does not automatically infer complete CRUD statements and full domain relationships solely from a Java class with fields.

### ORM: Mapping and Managing an Object Model

ORM stands for Object-Relational Mapping. An ORM such as Hibernate maps entities and relationships between entities to the relational model. Beyond data mapping, an ORM typically provides a persistence context, object identity management, change tracking, and state synchronization with the database.

Two names that often appear together should be distinguished:

- **Jakarta Persistence, commonly called JPA:** the API and behavioral specification for entity-based persistence.
- **Hibernate ORM:** a popular implementation of JPA, which also offers its own APIs and capabilities.

JPA is not the name of a JDBC driver, and ORM does not mean developers never write queries. You can still write JPQL, Criteria, or native SQL depending on your needs and the tool's capabilities.

### Relationship with JDBC

In a Java application accessing a relational database over JDBC, layers are typically structured as follows:

```text
Raw JDBC:      Java -> JDBC API -> JDBC driver -> database
MyBatis:       Java -> Mapper / SqlSession -> JDBC -> driver -> database
JPA/Hibernate: Java -> EntityManager / ORM -> JDBC -> driver -> database
```

Thus, choosing MyBatis or Hibernate does not mean removing JDBC from the foundation. You are choosing the level of abstraction and the responsibilities the framework takes on above JDBC.

## 2. A Shared Requirement for Comparison

Suppose a sales system has a `product` table. The DDL example below uses syntax suitable for PostgreSQL; when switching DBMS, check the corresponding data types and syntax.

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(19, 2) NOT NULL,
    active BOOLEAN NOT NULL
);
```

The application needs two operations:

1. Retrieve `id`, `name`, and `price` of active products whose price is at least `minPrice`, ordered by `id` descending.
2. Update the price of a product by `id`.

The SQL for the read operation is:

```sql
SELECT id, name, price
FROM product
WHERE active = TRUE
  AND price >= ?
ORDER BY id DESC;
```

We use `BigDecimal` for price to suit exact decimal data. A shared DTO for the read result can be defined as follows:

```java
package example.lesson;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal price;

    public ProductView() {
    }

    public ProductView(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

The following code snippets illustrate the data access layer. The application provides the JDBC driver, `DataSource`, or corresponding persistence configuration. Objects like `Connection`, `SqlSessionFactory`, and `EntityManager` must be created, configured, and lifecycle-managed at the application's infrastructure layer.

## 3. Implementation with Raw JDBC

With JDBC, application code writes SQL, binds parameters, and converts each result row into a DTO:

```java
package example.lesson;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public class ProductJdbcRepository {
    public List<ProductView> findActiveProducts(
            Connection connection, BigDecimal minPrice) throws SQLException {
        String sql = "SELECT id, name, price FROM product "
                + "WHERE active = TRUE AND price >= ? ORDER BY id DESC";

        List<ProductView> products = new ArrayList<>();
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, minPrice);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    products.add(new ProductView(
                            rows.getLong("id"),
                            rows.getString("name"),
                            rows.getBigDecimal("price")));
                }
            }
        }
        return products;
    }

    public int changePrice(Connection connection, Long id,
                           BigDecimal newPrice) throws SQLException {
        String sql = "UPDATE product SET price = ? WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, newPrice);
            statement.setLong(2, id);
            return statement.executeUpdate();
        }
    }
}
```

Because the methods receive `Connection` from outside, they only close the statements and result sets they create. Whoever provides the connection decides when to close the connection and when to end the transaction. This division allows multiple repository operations to participate in the same transaction.

Here, `id` is a non-null primary key, so `getLong("id")` is appropriate. If a numeric column can be null, reading it into a primitive type requires extra handling, such as checking `wasNull()`. This is an example of mapping details that raw JDBC leaves to the developer.

Notable points:

- The `minPrice` parameter corresponds to position `1` in the SELECT statement.
- Results are read row by row in a loop.
- Changing the DTO structure or returned columns can require updating mapping code.
- `changePrice()` only executes the UPDATE and returns the affected row count; the method does not commit on its own.
- A call to `productView.setPrice(...)` after the SELECT only changes the object in memory; it does not produce an UPDATE.

Raw JDBC works well when low-level control is needed or when there is a small amount of SQL, but as the number of queries grows, resource closing, binding, and mapping code easily becomes repetitive. You can build shared helper functions, though at that point the team is building part of a data access abstraction layer itself.

## 4. Implementation with MyBatis

### 4.1. Declaring the Mapper

The Mapper describes the data access contract using Java methods:

```java
package example.lesson;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> findActiveProducts(
            @Param("minPrice") BigDecimal minPrice);

    int changePrice(@Param("id") Long id,
                    @Param("newPrice") BigDecimal newPrice);
}
```

`@Param` explicitly names parameters so SQL can reference them via `#{minPrice}`, `#{id}`, and `#{newPrice}`. You do not manually implement this interface the way you wrote the JDBC repository class above; MyBatis creates a Mapper proxy based on the registered configuration.

### 4.2. Writing SQL and Result Mapping

A corresponding Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.lesson.ProductMapper">

    <resultMap id="productViewMap" type="example.lesson.ProductView">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findActiveProducts" resultMap="productViewMap">
        SELECT id, name, price
        FROM product
        WHERE active = TRUE
          AND price &gt;= #{minPrice}
        ORDER BY id DESC
    </select>

    <update id="changePrice">
        UPDATE product
        SET price = #{newPrice}
        WHERE id = #{id}
    </update>

</mapper>
```

`namespace` matches the fully qualified name of the interface; the statement `id` matches the method name. The Mapper XML must be loaded in the MyBatis configuration, and the interface must be registered in a manner suited to the runtime environment. For example, if the XML resides at resource `example/lesson/ProductMapper.xml`, plain MyBatis configuration can declare that resource in the `mappers` section:

```xml
<mappers>
    <mapper resource="example/lesson/ProductMapper.xml"/>
</mappers>
```

In Spring Boot, mapper scanning and XML loading are usually configured through the MyBatis-Spring integration. Simply creating the Java and XML files without registering or loading them is not enough to call the Mapper.

`resultMap` clearly shows which column goes into which property. For a DTO with a no-arg constructor and setters as in the example, MyBatis can instantiate the object and assign the values. MyBatis also supports auto-mapping or constructor mapping in suitable configurations; `resultMap` is useful for transparency or when column names, data types, and result structures are complex.

`<id>` in `resultMap` marks the identifier component when MyBatis maps results, which is especially helpful for nested structures. It does not create a primary key in the database or turn the DTO into a change-tracked entity.

### 4.3. Calling the Mapper via SqlSession

With plain MyBatis, the application can open a session from the configured factory:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    List<ProductView> products =
            mapper.findActiveProducts(new BigDecimal("100000.00"));
    // Use the result list within the required business scope.
}
```

This snippet uses `org.apache.ibatis.session.SqlSession`, `java.util.List`, and `java.math.BigDecimal`. `SqlSessionFactory` is typically created for long-term reuse; a specific `SqlSession` is tied to a unit of work and must not be arbitrarily shared across multiple threads.

Compared to raw JDBC, the Java side no longer iterates over `ResultSet` or binds each parameter on a statement. However, the SELECT statement is still written by you. When requirements change, such as adding a JOIN or optimizing filter conditions, you continue working directly with SQL.

### 4.4. MyBatis Returns Objects Without Automatic Change Tracking

Suppose you call:

```java
ProductView product = products.get(0);
product.setPrice(new BigDecimal("120000.00"));
```

This operation only changes the value in memory. MyBatis does not compare old and new DTO state to generate an UPDATE on commit. To save the new price, the application must invoke an update statement, such as `mapper.changePrice(product.getId(), product.getPrice())`.

MyBatis supports `association`, `collection`, and relational mapping techniques in query results. That capability does not mean the framework manages the entire entity graph lifecycle like an ORM.

## 5. Implementation Using the JPA/Hibernate Model

### 5.1. Entity Mapping

A minimal entity for the same table can be declared as follows:

```java
package example.lesson;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "product")
public class ProductEntity {
    @Id
    private Long id;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    protected ProductEntity() {
    }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
```

The example uses the `jakarta.persistence` package. Annotations are placed on fields so the provider accesses data by field; getter methods do not need to appear solely for this mapping snippet. The table is assumed to already exist; annotations do not guarantee that the system automatically creates or migrates the schema.

### 5.2. Querying by Entity and Properties

To read the same DTO, JPQL constructor projection can be used:

```java
List<ProductView> products = entityManager.createQuery(
        "select new example.lesson.ProductView(p.id, p.name, p.price) "
        + "from ProductEntity p "
        + "where p.active = true and p.price >= :minPrice "
        + "order by p.id desc",
        ProductView.class)
    .setParameter("minPrice", new BigDecimal("100000.00"))
    .getResultList();
```

`ProductEntity` and `p.price` are the entity name and Java property. The provider translates this query into SQL according to the mapping and database dialect. `ProductView`'s public constructor must match the selected values.

This is a difference from MyBatis: in the MyBatis example, you write table and column names directly in SQL; in JPQL, you query the entity model. An ORM still allows native SQL when direct work with database syntax is needed.

Note that the result above is a **DTO projection**. Even though the query ran through JPA, `ProductView` does not become a managed entity. Calling a setter on this DTO will not cause the ORM to update the table either.

### 5.3. Change Tracking Applies to Managed Entities

The lifecycle difference appears when an entity is loaded and remains inside the persistence context. The example below assumes `EntityManager` is open, uses resource-local transactions, and the entity is found:

```java
EntityTransaction transaction = entityManager.getTransaction();
transaction.begin();
try {
    ProductEntity product = entityManager.find(ProductEntity.class, 10L);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(new BigDecimal("120000.00"));
    transaction.commit();
} catch (RuntimeException exception) {
    if (transaction.isActive()) {
        transaction.rollback();
    }
    throw exception;
}
```

`EntityTransaction` belongs to `jakarta.persistence`. Under normal managed-entity conditions, the provider detects changes and synchronizes an UPDATE on flush, typically during commit. The example does not call a separate UPDATE method for each modified field.

This behavior is conditional: the object must be a managed entity inside the appropriate persistence context. A detached entity, a DTO, or an object newly instantiated with `new` is not automatically tracked just because its class resembles an entity.

The resource-local example illustrates the mechanism. In Spring or container-managed transaction environments, transaction boundaries are typically declared and controlled by the respective infrastructure rather than copying this `getTransaction()` pattern verbatim.

## 6. Comparison Table by Responsibility

| Criterion | Raw JDBC | MyBatis | ORM with JPA/Hibernate |
|---|---|---|---|
| Starting point | Connection, statement, and SQL | Mapper method bound to SQL | Entity, mapping, and persistence context |
| Who writes SQL? | Developer | Developer writes static SQL or describes dynamic SQL generation | Provider generates much of the SQL from entity operations, JPQL, or Criteria; native SQL remains available |
| Parameter binding | Manually call `setXxx()` by position | MyBatis binds from Mapper parameters | Provider binds query parameters and entity values |
| Result mapping | Manually read `ResultSet` and build objects | `resultMap`, auto-mapping, constructors, and TypeHandlers | Entity mapping or query projection |
| Modifying objects after reading | Does not auto-generate UPDATE | Does not auto-generate UPDATE | May auto-generate UPDATE for managed entities on flush |
| Multi-table relationships | Manual JOIN, grouping, and assembly | JOIN or nested queries, `association`/`collection` mappings | Entity relationship mapping and fetch plans |
| Entity lifecycle tracking | Not built in | No full ORM mechanism | Has persistence context and entity states |
| Caching | Provided manually by app or another layer | Session-level cache; configurable namespace-level cache | Persistence context has identity map; second-level cache depends on provider and config |
| Batching | `addBatch()` / `executeBatch()` | Has batch executor mode | Configurable batching; effectiveness depends on mapping and provider |
| Dialect dependency | SQL you write depends on DBMS | SQL you write depends on DBMS | Dialect handles many differences, though native SQL and specific features have limits |
| Resources and transactions | Coordinated by app or transaction manager | Coordinated by SqlSession or Spring integration | Coordinated by EntityManager and transaction manager |

Do not read this table as a ranking. For instance, less mapping code does not automatically guarantee better queries; more SQL control does not automatically guarantee the developer picked the right index or transaction boundary.

## 7. Transactions: Same Business Requirement, Different Coordination

Suppose changing a product's price must accompany writing a history record. Both statements must succeed or roll back together. Regardless of the approach used, this remains a database transaction requirement.

### Raw JDBC

In plain JDBC, whoever owns the connection can disable auto-commit, run the operations on the same connection, and then commit or roll back. A repository receiving a connection as in the example above must not close the connection or commit mid-way if the transaction belongs to the service layer.

If each repository opens its own connection, two operations do not automatically form a single transaction simply because they are called sequentially inside the same Java method.

### Plain MyBatis

`sqlSessionFactory.openSession()` opens a non-auto-commit session by default. A write operation must be committed at the appropriate boundary. Minimal example for a single price update:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        int changedRows = mapper.changePrice(
                10L, new BigDecimal("120000.00"));
        if (changedRows != 1) {
            throw new IllegalStateException("Product does not exist");
        }
        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Checking the affected row count has business significance: an UPDATE that executes without error yet matches zero records may still fail to meet the requirement. In systems using batching, execution timing and receiving updated row counts behave differently and must be handled according to the active executor mode.

Closing the session does not replace the business decision to commit. If a history record also needs to be written, that operation must be placed inside the same transaction unit before commit.

### With Spring Boot Integration

With MyBatis-Spring integration, Mappers are typically injected and `SqlSessionTemplate` coordinates sessions with the Spring transaction. The service layer can define boundaries with `@Transactional`, using an appropriately configured transaction manager and `DataSource`.

In that model, do not manually call `commit()`, `rollback()`, or `close()` on a Spring-managed session as in the plain MyBatis example. Similarly, an ORM or JDBC participating in a Spring transaction must obtain resources via the proper integration mechanism. Manually obtaining a connection not bound to the transaction can break the atomicity the service expects.

None of these options automatically resolves lost updates when multiple transactions modify the same product. Locking, isolation levels, conditional UPDATEs, and optimistic locking are separate design choices. An ORM can assist optimistic locking via version mapping; with MyBatis or JDBC, you can actively express version conditions in SQL and verify the updated row count.

## 8. Dynamic SQL, Caching, and Relationships: Avoiding Misconceptions About Automation

### Dynamic SQL Is Still Application-Defined SQL

When a search filter has many optional conditions, raw JDBC typically requires concatenating SQL fragments while managing a parameter list. MyBatis provides elements like `if`, `where`, `choose`, and `foreach` to describe SQL construction.

For example, if omitting the price condition is allowed:

```xml
<select id="findActiveProducts" resultMap="productViewMap">
    SELECT id, name, price
    FROM product
    <where>
        active = TRUE
        <if test="minPrice != null">
            AND price &gt;= #{minPrice}
        </if>
    </where>
    ORDER BY id DESC
</select>
```

This is a **replacement version** for the SELECT with the same `id` in the earlier example, not an addition of two statements with duplicate names. It illustrates MyBatis assisting SQL assembly; it does not mean the framework knows which business filters should exist. When changing the contract to allow `minPrice` to be null, both branches—with and without the price condition—must be tested.

### Parameter Binding Differs from Text Interpolation

In the MyBatis examples, `#{minPrice}` is bound as a JDBC parameter, similar to `?` in a `PreparedStatement`. `${...}` performs direct text substitution into SQL without the same value-binding mechanism.

Do not accept arbitrary user input to interpolate via `${...}`. For column names or sort directions that cannot be bound as values, map the input choice to a set of allowed column names and sort directions. JDBC and ORM follow the same principle whenever the application constructs SQL or query-language strings.

### Having Relationship Mappings Is Not Enough to Avoid N+1

Suppose you need to fetch 100 orders along with customer names:

- One query to fetch the list of orders followed by a separate query for each order's customer can produce a 1 + N query pattern.
- An appropriate JOIN or batched loading strategy can reduce database round trips, though returned row counts and duplicate data must be reviewed.

MyBatis can trigger N+1 if nested selects are poorly designed. ORM can hit N+1 due to relationship fetching strategies. Raw JDBC can also hit it if Java code executes SELECT inside a loop. The issue lies in the actual data access pattern, not merely the framework name.

### Cache Is Not Change Tracking

MyBatis's session-level cache can reuse query results under suitable conditions; scope and behavior depend on configuration, cache keys, and invalidating operations. Namespace-level caching must be explicitly configured; you should not assume every Mapper has second-level caching enabled.

The fact that a session can retain or reuse results does not make MyBatis an ORM with dirty checking. You still must call UPDATE to persist DTO changes.

With an ORM, the persistence context manages entity identities and states. It is not a general query cache for arbitrary queries either. You should not assume running any two queries will always bypass a second database hit.

## 9. How Should Performance Be Evaluated?

Claims such as "JDBC is always fastest," "MyBatis is always faster than ORM," or "ORM is always slow" ignore the execution context.

A single call to fetch products can incur costs from:

- Execution plans, indexes, JOINs, sorting, and rows scanned.
- Number of database round trips and network latency.
- Number of columns and rows transferred, plus object instantiation cost.
- Connection pool usage, transactions, locks, and connection hold time.
- Active fetch, cache, flush, and batching mechanisms.

If JDBC and MyBatis execute the same SQL with the same parameters on the same data, the database-side work can be very similar. Remaining differences in the Java layer may still be worth measuring, but you cannot deduce the gap solely from line count.

An ORM can keep business code concise, yet a fetch plan causing N+1 will multiply queries. MyBatis lets you see the SQL clearly, yet a SQL query unable to use an index can still be slow. Batching in all three approaches must also be verified against the actual driver and database.

When evaluating an option, confirm the actual SQL and parameters, number of statements, rows returned, and execution plan. Then measure with data volumes and transaction boundaries close to the application's actual needs.

## 10. Choosing an Approach by Scenario

| Scenario | Approach worth considering | Reasons to verify |
|---|---|---|
| Small utility with few SQL operations needing fine-grained JDBC API control | Raw JDBC | Boilerplate remains small; team accepts managing binding, mapping, and resources manually |
| System with an existing schema, many reporting queries, JOINs, and DBMS-specific SQL features | MyBatis | SQL is a core design concern; need to map many result shapes to DTOs |
| Application with many entities and relationships, and frequent updates based on object state | ORM | Evaluate benefits from persistence context, dirty checking, and relationship mapping |
| Some simple flows, some highly specialized analytical queries | Can combine | Need clear boundaries on transactions, write ownership, and data consistency |

These scenarios are starting points for analysis, not rigid rules. MyBatis handles CRUD well; ORMs can run reporting queries or native SQL; JDBC can still work in large systems given an appropriate architecture.

If combining MyBatis and JPA to modify the same data, remember that an UPDATE via MyBatis does not automatically update entities currently held in JPA's persistence context. The application must coordinate flush order, appropriate refresh or clear calls, and related caches. Do not call clear indiscriminately when uncommitted entity changes exist, because entities will become detached. Sharing the same `DataSource` is not enough by itself to prove both mechanisms participate in the same transaction.

A well-founded decision should answer: does the team want to work primarily with SQL statements or with entity state; which query patterns dominate; who is responsible for verifying SQL, transactions, and mappings; and which tool helps the team carry out those responsibilities most clearly?

## 11. Claims to Distinguish

| Claim | More accurate understanding |
|---|---|
| "MyBatis replaces JDBC." | MyBatis reduces repetitive JDBC boilerplate and typically executes via JDBC underneath. |
| "Having object mapping means having a full ORM." | Mapping data rows to objects differs from managing entity lifecycle and change tracking. |
| "Using Hibernate means writing no queries." | You still need to design JPQL, Criteria, native SQL, and appropriate fetch plans. |
| "Modifying a DTO then committing makes MyBatis save it." | MyBatis requires an explicit INSERT, UPDATE, or DELETE statement to be called. |
| "Every object returned by JPA auto-saves changes." | DTO projections are not managed entities; detached entities are not dirty-checked in the old context either. |
| "Hand-written SQL is guaranteed optimal." | Execution plans, indexes, data volume, and access counts still need checking. |
| "Spring Boot makes transactions automatically right." | Infrastructure and transaction boundaries must be configured properly, and resources must actually participate in that transaction. |

## 12. Self-Check Through Small Decisions

### Scenario 1: Need to Rename a Column in SELECT

The query returns `product_name` while the DTO has property `name`. Which part is responsible for the mapping?

- With raw JDBC, update the code reading the column and assigning it to the object.
- With MyBatis, declare `column="product_name"` and `property="name"` in `resultMap`, or use an appropriate SQL alias when choosing auto-mapping.
- With ORM, distinguish entity column mappings from aliases or projection types in use; JPQL works with entity property names, whereas native SQL has its own result mapping requirements.

### Scenario 2: Read Product List Has Prices Modified in Java

You call setters on `ProductView` from the examples. Does any tool automatically write the new price?

None in these three DTO-reading examples. JDBC and MyBatis require explicit update commands; JPA constructor projection also returns DTOs. To demonstrate ORM dirty checking, you must work with a managed entity such as in the `entityManager.find(...)` example inside a transaction.

### Scenario 3: Query Slows Down After Adding Related Information

Do not switch frameworks immediately. First check whether queries run inside a loop, the number of executed statements, the number of rows returned, JOIN conditions, and the execution plan. Then pick a fix suited to the tool in use.

### Scenario 4: Choosing MyBatis for This Module

You need to actively design SQL and map it consistently to Java. The next learning path is mastering the Mapper contract, `SqlSession` lifecycle, parameter binding, `resultMap`, dynamic SQL, and `TypeHandler`. Once mapping is clear, connect them with transactions, caching, batching, and Spring Boot integration, then verify with query tests and optimization on the target database.
