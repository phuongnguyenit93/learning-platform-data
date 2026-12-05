# @Table and Table Name Mapping

In **Spring Data Cassandra**, each Java entity typically corresponds to an Apache Cassandra table. The `@Table` annotation specifies the **CQL table name** that the framework uses when reading or writing that entity. Mapping the table name correctly is the foundation for `CassandraRepository` and `CassandraTemplate` to access the right data; however, the annotation itself does not design the partition key, create relationships between tables, or guarantee that the table already exists.

This lesson belongs to the **Entity Mapping** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module focuses on accessing Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL, while placing query-driven table design, partition keys, consistency levels, paging, and distributed performance in the right context. With those requirements, we need to answer clearly: **which table does a Java class point to, in which keyspace, and with which columns and keys?**

After completing this lesson, you will be able to:

1. Declare `@Table` from the correct package and specify a table name regardless of the Java class name.
2. Distinguish between table name mapping, column name mapping, and primary key mapping.
3. Explain the difference between unquoted CQL identifiers and case-sensitive double-quoted identifiers.
4. Cross-check an entity against the CQL schema and the keyspace configured in the Spring application.
5. Diagnose wrong-table, wrong-column-name, and incompatible schema change errors.

## 1. Role of @Table in Saving and Reading

When a repository operates on an entity, Spring Data Cassandra reads the mapping metadata of that class, combines column/key information to construct the appropriate CQL statement, and delegates execution to the Java Driver.

```mermaid
flowchart TD
    A["Service: findById / save / select"] --> B["Repository / CassandraTemplate"]
    B --> C["Java entity metadata"]
    C --> D["@Table: table name"]
    C --> E["@PrimaryKey and @Column: keys and columns"]
    D --> F["CQL accessing table in keyspace"]
    E --> F
    F --> G["CqlSession and Java Driver"]
    G --> H["Cluster: token, replica, consistency"]
```

Each annotation answers a distinct question:

| Annotation | Meaning | Example |
| --- | --- | --- |
| `@Table` | Which CQL table does the entity point to? | `@Table("customer_profiles")` |
| `@Column` | Which CQL column does this property correspond to? | `@Column("display_name")` |
| `@PrimaryKey` | Which property/key object is the primary key? | `@PrimaryKey private UUID id;` |
| `@PrimaryKeyClass` | Which class groups the composite key components? | `BookingKey` |
| `@PrimaryKeyColumn` | Is the key component a partition or clustering column, and in what order? | `type = PrimaryKeyType.PARTITIONED` |

`@Table` is placed on the **entity type**, not on individual repository methods. It determines the default target table for mapping operations on that type. Locating the partition and replicas still depends on the **partition key value**, partitioner, replication strategy, and topology.

## 2. Minimal Example: CustomerProfile Entity

Suppose the application has a keyspace `rental_learning` and a table created with CQL:

```sql
CREATE TABLE IF NOT EXISTS rental_learning.customer_profiles (
    id uuid PRIMARY KEY,
    display_name text,
    status text
);
```

The table is named `customer_profiles`; the `id` column is the sole primary key and also the partition key. The Java entity can be named differently from the table:

```java
package example.cassandra.model;

import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profiles")
public class CustomerProfile {

    @PrimaryKey
    private UUID id;

    @Column("display_name")
    private String displayName;

    @Column("status")
    private String status;

    public CustomerProfile() {}

    public CustomerProfile(UUID id, String displayName, String status) {
        this.id = id;
        this.displayName = displayName;
        this.status = status;
    }

    public UUID getId() { return id; }
    public void setId(UUID id) { this.id = id; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

Reading the mapping from top to bottom:

- `CustomerProfile` is the **Java class** name, which does not have to match the table name.
- `@Table("customer_profiles")` declares the **physical table** that the entity will access.
- `@PrimaryKey` indicates that `id` participates in the primary key; the column name matches the Java field in this example.
- `@Column("display_name")` connects the Java property `displayName` to the CQL column `display_name`. Explicit naming avoids relying on naming strategy defaults.
- The `status` column is declared explicitly so the example is easy to cross-check, even though the Java and CQL names are identical.

`@Table("customer_profiles")` and `@Table(value = "customer_profiles")` are two equivalent ways to specify the table name.

### Importing the Correct Annotation

For Spring Data Cassandra, you need:

```java
import org.springframework.data.cassandra.core.mapping.Table;
```

Do not use these by mistake:

```java
// This is a JPA annotation and does not replace Cassandra mapping:
// import jakarta.persistence.Table;
// import javax.persistence.Table;
```

Especially in projects that use both JPA and Cassandra, an IDE may auto-import `Table` from another library. Check the `import` statement rather than just looking for `@Table` in the code.

## 3. Distinguishing Class Name, Table Name, Column Name, and Keyspace

| Scope | Example Value | Where Is It Chosen? |
| --- | --- | --- |
| Java class | `CustomerProfile` | Java source code |
| CQL table | `customer_profiles` | DDL and `@Table` |
| Java property | `displayName` | Java field/getter |
| CQL column | `display_name` | DDL and `@Column` |
| Keyspace | `rental_learning` | Cluster/session configuration and schema |
| Partition key | `id` | CQL `PRIMARY KEY` and key mapping |

Spring Data Cassandra has a mechanism to derive names from Java classes/properties via a naming strategy. However, this derivation can depend on the framework version and project configuration. For tables pre-created with CQL, **explicitly declaring `@Table` and the necessary `@Column` annotations** helps prevent unintended changes when renaming a Java class or switching naming strategies.

A class named `CustomerProfile` does not by itself prove that the table must be named `customer_profile`, `customerprofile`, or `customer_profiles`. The source of truth is the **actual CQL schema** and the mapping metadata that generates the statements.

### Can @Table Be Omitted?

In supported configurations, Spring Data can use default naming conventions when no table name is explicitly specified. However, you should not rely on a name-guessing rule when a project has a fixed CQL schema or is upgrading across versions. Writing `@Table("customer_profiles")` makes the **mapping intent** explicit and helps reviewers verify it directly.

## 4. Identifier Naming Rules in CQL

CQL distinguishes between **unquoted identifiers** and **double-quoted identifiers**. This is a major source of confusion when mapping table names.

### 4.1. Unquoted Names

Unquoted names are treated by CQL as case-insensitive and normalized to lowercase. Therefore, the following statements refer to the same `customer_profiles` table:

```sql
SELECT id, display_name
FROM customer_profiles
WHERE id = 1dd933e2-d043-45f1-b9d9-c2b8110cece5;

SELECT id, display_name
FROM CUSTOMER_PROFILES
WHERE id = 1dd933e2-d043-45f1-b9d9-c2b8110cece5;
```

**Recommendation:** for new tables, use **`lower_snake_case`** names, such as `bookings_by_customer_day`, for consistency across CQL, the Java Driver, Spring Data, and migration tools.

### 4.2. Double-Quoted Names

If a table is created as:

```sql
CREATE TABLE rental_learning."CustomerProfiles" (
    id uuid PRIMARY KEY,
    display_name text
);
```

then the name `"CustomerProfiles"` is case-sensitive and **differs** from `customerprofiles` or `customer_profiles`. Mapping to a table like this requires checking how the mapping framework generates **quoted CQL identifiers**; simply putting an uppercase string in the annotation without understanding escaping/quoting rules can produce the wrong target name.

| CQL Declaration | Logical Name | Key Point to Remember |
| --- | --- | --- |
| `CREATE TABLE customer_profiles ...` | `customer_profiles` | Suitable for lowercase table names |
| `CREATE TABLE Customer_Profiles ...` | `customer_profiles` | Does not create a separate mixed-case table |
| `CREATE TABLE "CustomerProfiles" ...` | `CustomerProfiles` | Must preserve exact casing and quoting |
| `CREATE TABLE "customer_profiles" ...` | `customer_profiles` | Name is lowercase, though clear conventions should still be kept |

In many projects, **avoiding quoted identifiers with uppercase letters** is the simplest way to reduce errors. When working with legacy schemas, you must cross-check the **DDL, mapping metadata, and the actual executed CQL**, rather than guessing.

## 5. Keyspace and Table Are Two Independent Scopes

A cluster can have two tables with the same name in two keyspaces:

```text
rental_learning.customer_profiles
rental_staging.customer_profiles
```

`@Table("customer_profiles")` specifies the table name. In typical Spring Boot configurations, the **default keyspace** comes from the session configuration. For example, with Spring Boot 3.x:

```yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: rental_learning
```

When a CQL statement does not specify a keyspace, `CqlSession` and the mapping infrastructure use the configured keyspace context. Therefore, a "table not found" error can occur even when `@Table` is correct, if the application is connected to a **different keyspace or cluster**.

**Version note:** different generations of Spring Boot may use different Cassandra property names; the example above follows the `spring.cassandra.*` style of Boot 3.x. Check the configuration metadata for your application's version.

When writing CQL manually, the fully qualified name can be specified:

```sql
SELECT id, display_name
FROM rental_learning.customer_profiles
WHERE id = 1dd933e2-d043-45f1-b9d9-c2b8110cece5;
```

Do not treat `@Table` as a place to store authentication details, datacenter settings, or replication factors. Those settings belong to the keyspace, topology, and `CqlSession`/driver.

## 6. Practical Example: Table Name Tied to Query Pattern

Suppose a booking application needs a feature to "fetch the 20 most recent bookings for a customer on a given day". Cassandra typically designs tables around the **queries to be served**:

```sql
CREATE TABLE IF NOT EXISTS rental_learning.bookings_by_customer_day (
    customer_id uuid,
    booking_day date,
    created_at timestamp,
    booking_id uuid,
    status text,
    total_amount_cents bigint,
    PRIMARY KEY ((customer_id, booking_day), created_at, booking_id)
) WITH CLUSTERING ORDER BY (created_at DESC, booking_id ASC);
```

The partition key of the table is **`(customer_id, booking_day)`**. The two columns `created_at` and `booking_id` are clustering columns. The name `bookings_by_customer_day` describes the query path; `@Table` maps the entity to that exact name:

```java
@Table("bookings_by_customer_day")
public class BookingByCustomerDay {
    // Properties and keys are mapped according to the schema.
}
```

### Composite Keys Must Be Declared Separately

To describe the primary key, you can use `@PrimaryKeyClass` and `@PrimaryKeyColumn`:

```java
package example.cassandra.model;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class BookingKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "booking_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bookingDay;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "booking_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID bookingId;

    // Add constructors, getters/setters, equals, and hashCode.
}
```

Entity:

```java
package example.cassandra.model;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_customer_day")
public class BookingByCustomerDay {

    @PrimaryKey
    private BookingKey key;

    @Column("status")
    private String status;

    @Column("total_amount_cents")
    private Long totalAmountCents;

    // Add constructors and getters/setters.
}
```

The composite snippets here are meant to explain the annotations; before compiling, add the missing Java methods and consistent `equals`/`hashCode` for the key. `LocalDate`, `Instant`, `UUID`, and `Long` correspond to the common CQL types `date`, `timestamp`, `uuid`, and `bigint`.

Key takeaways:

1. `@Table` **specifies the table** `bookings_by_customer_day`.
2. `@PrimaryKey` binds the `key` field to the row's key.
3. `@PrimaryKeyColumn(type = PARTITIONED)` defines the key portion used by Cassandra to compute the token.
4. `@PrimaryKeyColumn(type = CLUSTERED)` defines the ordering and row identification within a partition.
5. `@Column("total_amount_cents")` maps a column name that differs from the `totalAmountCents` property name.

A correct `@Table` with a wrong partition key can still cause invalid requests, writes to the wrong partition, or incomplete reads. **The mapping must match the entire CQL primary key**, not just the table name.

## 7. How Repository and CassandraTemplate Use the Table Name

With the `CustomerProfile` entity from Section 2, a repository can be declared as:

```java
package example.cassandra.repository;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import example.cassandra.model.CustomerProfile;

public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {
}
```

Example usage:

```java
UUID id = UUID.fromString("1dd933e2-d043-45f1-b9d9-c2b8110cece5");

repository.save(new CustomerProfile(id, "Mai", "ACTIVE"));
CustomerProfile customer = repository.findById(id).orElse(null);
```

The repository reads the metadata of `CustomerProfile`, so it uses the `customer_profiles` table and maps the corresponding columns. Renaming the Java class while keeping `@Table("customer_profiles")` does not change the physical table name.

`CassandraTemplate` also uses mapping metadata when you pass the entity type:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query byId = Query.query(Criteria.where("id").is(id));
CustomerProfile found =
        cassandraTemplate.selectOne(byId, CustomerProfile.class);
```

The lookup by `id` aligns with the partition key of `customer_profiles`. If a query does not use an appropriate partition key, the template/repository cannot automatically perform a JOIN or redistribute data to optimize it.

### Does Manual CQL Use @Table Metadata?

When writing CQL strings directly with `CqlSession`:

```java
session.execute(
    "SELECT id, display_name, status " +
    "FROM rental_learning.customer_profiles " +
    "WHERE id = 1dd933e2-d043-45f1-b9d9-c2b8110cece5"
);
```

The driver sends the exact **table name written in the CQL statement**, rather than reading `@Table` from any Java class. When mixing repositories, templates, and direct CQL, make sure they point to the same table.

For input values that vary per request, prefer `PreparedStatement` and bind values. **Table names/CQL identifiers are not column values to be bound with `?`**; dynamic table names must be strictly controlled and are usually a sign that the data model should be revisited.

## 8. @Table Does Not Create or Rename Physical Tables

Defining:

```java
@Table("customer_profiles")
public class CustomerProfile {
    // ...
}
```

does not automatically mean that Cassandra already has the `customer_profiles` table. `@Table` is **mapping metadata**. Table creation depends on CQL migrations or a schema action policy configured separately according to the Spring Data/application version.

A generally safer workflow:

1. Design the CQL table around the queries and partition keys you need to serve.
2. Create/migrate the table into the target keyspace in the corresponding environment.
3. Write `@Table`, `@PrimaryKey`/`@PrimaryKeyColumn`, and `@Column` closely matching the DDL.
4. Read/write a test record via the repository or template.
5. Compare the result with a direct CQL query, verifying consistency and paging as needed.

To inspect the schema in `cqlsh`:

```sql
DESCRIBE TABLE rental_learning.customer_profiles;

SELECT id, display_name, status
FROM rental_learning.customer_profiles
WHERE id = 1dd933e2-d043-45f1-b9d9-c2b8110cece5;
```

`DESCRIBE TABLE` shows the actual table name and columns. When the application encounters read errors, compare the **table name**, **column names**, **data types**, **primary key**, and **keyspace**.

### Changing @Table Does Not Migrate Data

Suppose an entity initially uses:

```java
@Table("bookings_by_customer_day")
public class BookingByCustomerDay {
    // ...
}
```

And is later changed to `@Table("bookings_by_customer_hour")`. Spring Data will attempt to access the new table, but **it will not copy old rows** over to it. If you want to change from daily partitioning to hourly partitioning, you typically need to create a new schema, backfill, adjust the read/write flows, verify the data, and then shift traffic.

Cassandra does not allow changing the primary key of an existing table with data via a simple `ALTER TABLE` command. Therefore, a single annotation change can carry **significant migration cost**.

## 9. Name Tables by Query Pattern, Avoid Dynamic Per-Tenant Tables

In Cassandra, tables are typically designed per lookup path:

| Query to Serve | Possible Table Name | Partition Key to Consider |
| --- | --- | --- |
| Customer profile by ID | `customer_profiles` | `id` |
| A customer's bookings by day | `bookings_by_customer_day` | `(customer_id, booking_day)` |
| A property's bookings by day | `bookings_by_property_day` | `(property_id, booking_day)` |
| Tenant events in an hour | `events_by_tenant_hour` | `(tenant_id, event_hour)` |

`@Table("bookings_by_customer_day")` does not automatically let you query all bookings by `property_id` if the table lacks that query path. You may need another table keyed by `property_id`, along with data synchronization logic and appropriate consistency requirements.

Avoid creating a separate table per tenant by default and trying to swap `@Table` at runtime. The annotation maps an entity type via metadata; it is **not a parameter for selecting a table name per HTTP request**. For multi-tenancy, design partition keys, keyspaces, permissions, and connections based on actual requirements.

If multiple tables store different slices of the same business entity, use clearly named entities/DAOs or controlled CQL queries. Reusing a single entity and ambiguously swapping table names easily leads to bugs when partition keys or schemas differ.

## 10. Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Repository reports table does not exist | Wrong `@Table`, wrong keyspace, or table not created | Check `DESCRIBE TABLE` and session configuration |
| Direct CQL works, repository fails | `FROM` in CQL differs from the name mapped by the entity | Compare the CQL query and `@Table` |
| Framework accesses non-existent `displayName` column | Property-to-`display_name` mapping is incorrect | Check `@Column` and naming strategy |
| `@Table` is present but framework ignores it | Imported JPA annotation instead of Spring Data Cassandra | Check the full package of `Table` |
| Uppercase table name reported as non-existent | Incorrect casing or identifier quoting | Check the DDL and generated CQL |
| Application writes to unintended environment | Session uses a different keyspace or cluster | Verify `keyspace-name`, contact points, and connection details |
| Reads by another condition are slow | Table's partition key does not match the query | Review the schema and query-driven table design |
| Changing `@Table` makes old data "disappear" | Mapping now points to a new table without backfill | Plan migration and parallel verification |

### Repeatable Troubleshooting Workflow

1. Check the `import` and `@Table` value in the entity.
2. Verify the **cluster/keyspace** that `CqlSession` is actually using.
3. Run `DESCRIBE TABLE` to confirm the table exists and inspect its columns.
4. Cross-check `@Column`, `@PrimaryKey`, and `@PrimaryKeyColumn` against the DDL.
5. Run a query using the **exact partition key** from `cqlsh`.
6. Run the equivalent through the repository/template; if behavior differs, inspect mapping metadata, quoting, conversions, and the executed CQL.

Avoid using `ALLOW FILTERING` or full-table scans just to "prove a query runs": syntactic success does not mean the query is suitable for distributed Cassandra.

## 11. Hands-On Verification Exercise

**Step 1:** In the existing `rental_learning` keyspace, create the table:

```sql
CREATE TABLE IF NOT EXISTS rental_learning.customer_profiles (
    id uuid PRIMARY KEY,
    display_name text,
    status text
);
```

**Step 2:** Use the `CustomerProfile` entity from Section 2, keeping `@Table("customer_profiles")`, `@PrimaryKey` on `id`, and `@Column("display_name")`.

**Step 3:** Save a profile using the repository:

```java
UUID id = UUID.fromString("1dd933e2-d043-45f1-b9d9-c2b8110cece5");

repository.save(new CustomerProfile(id, "Mai", "ACTIVE"));

CustomerProfile loaded = repository.findById(id).orElseThrow();
System.out.println(loaded.getDisplayName());
```

The expected output is `Mai` if Spring has configured the session/keyspace, entity/repository scanning, and schema properly.

**Step 4:** Cross-check with CQL:

```sql
SELECT id, display_name, status
FROM rental_learning.customer_profiles
WHERE id = 1dd933e2-d043-45f1-b9d9-c2b8110cece5;
```

The expected result has `display_name = 'Mai'` and `status = 'ACTIVE'`.

**Step 5:** Only in a lab environment, try changing the annotation to `@Table("customer_profile_wrong")` without creating that table. The repository may report that the table does not exist. This illustrates that `@Table` changes the **entity's query target**, rather than automatically creating or renaming tables. Revert the annotation after the exercise.

## 12. Self-Check Questions

**Question 1.** CQL has a `customer_profiles` table, but the Java class is named `CustomerProfile`. Which annotation specifies the table?

<details>
<summary>Hint</summary>

`@Table("customer_profiles")` from `org.springframework.data.cassandra.core.mapping.Table`. The class name and table name can differ.
</details>

**Question 2.** The `displayName` property corresponds to the `display_name` column. Is `@Table` alone enough to ensure the mapping is correct?

<details>
<summary>Hint</summary>

No. `@Table` maps the table, while `@Column("display_name")` explicitly specifies the column name if you do not want to rely on a naming strategy.
</details>

**Question 3.** A table is created under the name `"CustomerProfiles"`. Why might `@Table("customerprofiles")` point to the wrong target?

<details>
<summary>Hint</summary>

Because the quoted identifier `"CustomerProfiles"` is case-sensitive. You must check the metadata and how Spring Data generates quoted CQL identifiers, or use consistent lowercase names whenever possible.
</details>

**Question 4.** Does changing `@Table("bookings_by_customer_day")` to `@Table("bookings_by_customer_hour")` move old data to the new table?

<details>
<summary>Hint</summary>

No. That is only a mapping metadata change; moving data requires schema changes, migration/backfill, and adjusting how the partition key is computed.
</details>

**Question 5.** Why isn't having the right `@Table` name enough for a repository to retrieve a list by a column outside the partition key?

<details>
<summary>Hint</summary>

Because Cassandra locates data by partition key and orders rows within a partition by clustering columns. `@Table` does not create indexes or JOINs for other queries. You need to design tables around the query paths to be served.
</details>

## 13. Key Takeaways

- **`@Table` binds a Spring Data Cassandra entity to a CQL table name**. Make sure to use the Spring Data Cassandra annotation rather than confusing it with JPA.
- **`@Column` maps a property to a column**; **`@PrimaryKey`/`@PrimaryKeyColumn` map the key**. A correct table name does not guarantee a correct data model.
- **Tables live inside a keyspace**, and the session must connect to the right cluster and keyspace. When a "table not found" error occurs, check all three layers.
- **Unquoted CQL names generally normalize to lowercase**; double-quoted names are case-sensitive. Prefer `lower_snake_case` for compatibility.
- **Annotations do not automatically migrate data or alter physical primary keys**. Any schema change requires an appropriate migration plan.
- **Repositories and `CassandraTemplate`** use entity metadata; **direct CQL via `CqlSession`** uses the name written in the statement.
- Cassandra table design must start from **queries, partition keys, consistency, and paging**, and only then map the entity with `@Table` to match.

### References

- [Spring Data for Apache Cassandra – Object mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – Cassandra repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – CQL definitions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/definitions.html)
